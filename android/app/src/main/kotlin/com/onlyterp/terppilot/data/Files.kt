package com.onlyterp.terppilot.data

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyPermanentlyInvalidatedException
import android.security.keystore.KeyProperties
import android.util.Base64
import com.onlyterp.terppilot.services.PhoneText
import java.io.DataInputStream
import java.io.File
import java.io.FileOutputStream
import java.nio.channels.Channels
import java.nio.channels.FileChannel
import java.nio.file.Files
import java.nio.file.NoSuchFileException
import java.nio.file.StandardCopyOption
import java.security.KeyStore
import java.security.UnrecoverableKeyException
import javax.crypto.AEADBadTagException
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec
import kotlinx.serialization.json.*
import terp.core.Closed
import terp.core.Keys
import terp.core.Store
import terp.core.Line
import terp.core.Trouble

/** Private files, outside both backup and device transfer. */
class FileStore(private val context: Context) : Store {
    private fun file(name: String): File {
        require(name.matches(Regex("""[A-Za-z0-9_.-]+""")))
        return File(context.noBackupFilesDir, "terp-$name")
    }

    override fun read(name: String): String? {
        try {
            FileChannel.open(file(name).toPath()).use { channel ->
                val size = channel.size()
                require(size <= LIMIT)
                val bytes = ByteArray(size.toInt())
                DataInputStream(Channels.newInputStream(channel)).readFully(bytes)
                return bytes.decodeToString(throwOnInvalidSequence = true)
            }
        } catch (_: NoSuchFileException) {
            return null
        } catch (_: Exception) {
            // Only a genuinely missing file means there was no private list.
            throw Trouble(Line(PhoneText.READ_FAILED))
        }
    }

    /** A crash between writing and renaming can leave a copy behind, or the private list that was being checked. Once at the start, before anything is written. */
    fun tidy() {
        context.noBackupFilesDir.listFiles { file -> file.name.startsWith("terp") && file.name.endsWith(".tmp") || file == file(Closed.DRAFT) }?.forEach { it.delete() }
    }

    private fun changed(name: String) {
        if (name in listOf("routines", "history", "settings", "keys")) com.onlyterp.terppilot.widgets.Widgets.changed()
    }

    override fun write(name: String, text: String) {
        try {
            val dest = file(name)
            val bytes = text.encodeToByteArray(throwOnInvalidSequence = true)
            require(bytes.size <= LIMIT)
            val temp = File.createTempFile("terp", ".tmp", dest.parentFile)
            try {
                FileOutputStream(temp).use {
                    it.write(bytes)
                    it.fd.sync()
                }
                Files.move(temp.toPath(), dest.toPath(), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING)
                changed(name)
            } finally {
                temp.delete()
            }
        } catch (_: Exception) {
            throw Trouble(Line(PhoneText.SAVE_FAILED))
        }
    }

    override fun delete(name: String) {
        try {
            if (Files.deleteIfExists(file(name).toPath())) changed(name)
        } catch (_: Exception) {
            throw Trouble(Line(PhoneText.REMOVE_FAILED))
        }
    }

    private companion object { const val LIMIT = 8 * 1024 * 1024 }
}

/** One authenticated envelope for all the saved keys. Android chooses a new IV for each write. */
class SafeKeys(private val context: Context) : Keys {
    private val files = FileStore(context)
    private val android get() = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }

    /** After confirmation, remove even keys belonging to servers that are no longer selected. */
    internal fun clear() = synchronized(lock) {
        val vault = android
        if (vault.containsAlias(ALIAS)) vault.deleteEntry(ALIAS)
        files.delete(FILE)
    }

    private fun create(): SecretKey {
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        generator.init(KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
            .setKeySize(256)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .build())
        return generator.generateKey()
    }

    /** Nothing when there is a file that can't be read now. Looking at it never deletes it. */
    private fun read(): Map<String, String>? {
        val saved = files.read(FILE) ?: return emptyMap()
        try {
            val secret = android.getKey(ALIAS, null) as? SecretKey ?: return null
            val bytes = Base64.decode(saved, Base64.NO_WRAP)
            require(bytes.size >= IV + 16)
            val cipher = Cipher.getInstance(CIPHER)
            cipher.init(Cipher.DECRYPT_MODE, secret, GCMParameterSpec(128, bytes, 0, IV))
            val plain = cipher.doFinal(bytes, IV, bytes.size - IV)
            return Json.parseToJsonElement(plain.decodeToString()).jsonObject.mapValues {
                it.value.jsonPrimitive.also { value -> require(value.isString) }.content
            }
        } catch (_: UnrecoverableKeyException) {
            // Android also says this when its key store is only busy. The next try may work.
        } catch (_: KeyPermanentlyInvalidatedException) {
        } catch (_: AEADBadTagException) {
            // Includes a key replaced since the last save.
        } catch (_: IllegalArgumentException) {
            // The file was cut short or damaged.
        }
        return null
    }

    /** The No brain choice keeps every saved connection, including older custom addresses. */
    internal fun hasSavedKey(): Boolean = synchronized(lock) {
        try { read().orEmpty().values.any { it.isNotBlank() } } catch (_: Exception) { false }
    }

    /** Keys were saved and can't be read any more. The page says so, and the user enters theirs again. */
    internal fun lost(): Boolean = synchronized(lock) { try { read() == null } catch (_: Exception) { true } }

    /** No usable key means the app must ask for it again. Never substitute a different one. */
    override fun get(name: String): String? = synchronized(lock) {
        try { read()?.get(name) } catch (_: Exception) { null }
    }

    override fun set(name: String, key: String?) = synchronized(lock) {
        try {
            val saved = read() ?: run { Thread.sleep(300); read() }
            // Still lost. The page has said so, and the user saves or removes a key now: begin again rather than refuse for good.
            if (saved == null) clear()
            val keys = saved.orEmpty().toMutableMap()
            if (key.isNullOrBlank()) keys.remove(name) else keys[name] = key
            if (keys.isEmpty()) return@synchronized files.delete(FILE)

            val secret = android.getKey(ALIAS, null) as? SecretKey ?: create()
            val cipher = Cipher.getInstance(CIPHER)
            cipher.init(Cipher.ENCRYPT_MODE, secret)
            check(cipher.iv.size == IV)
            val plain = JsonObject(keys.mapValues { JsonPrimitive(it.value) }).toString().toByteArray()
            val bytes = cipher.iv + cipher.doFinal(plain)
            files.write(FILE, Base64.encodeToString(bytes, Base64.NO_WRAP))
        } catch (_: Exception) {
            throw Trouble(Line(PhoneText.SAVE_KEY_FAILED))
        }
    }

    private companion object {
        val lock = Any()
        const val FILE = "keys"
        const val ALIAS = "terp.keys"
        const val CIPHER = "AES/GCM/NoPadding"
        const val IV = 12
    }
}
