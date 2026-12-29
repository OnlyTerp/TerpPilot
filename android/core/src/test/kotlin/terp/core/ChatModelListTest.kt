package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
import terp.core.brains.AddressBrain

class ChatModelListTest {
    @Test fun mixedCatalogKeepsChatAndUnknownModelsInServerOrder() = runBlocking {
        BrainServer { send("""{"data":[
            {"id":"vectors","type":"embeddings"},
            {"id":"audio-chat","architecture":{"output_modalities":["audio","text"]}},
            {"id":"paint","architecture":{"output_modalities":["image"]}},
            {"id":"rerank","type":"reranker"},
            {"id":"vision","architecture":{"modality":"text+image->text"}},
            {"id":"features","architecture":{"modality":"text->embedding"}},
            {"id":"text-embedding-3-small"},{"id":"local/nomic-embed-text:latest"},
            {"id":"custom-image-chat"},{"id":"unlisted","type":"custom"}
        ]}""") }.use { server ->
            assertEquals(listOf("audio-chat", "vision", "custom-image-chat", "unlisted"),
                AddressBrain.models(server.base))
            assertEquals(1, server.requests.size)
        }
    }

    @Test fun explicitOutputsComeBeforeGuessesBasedOnTheName() = runBlocking {
        BrainServer { send("""{"data":[
            {"id":"local/bge-m3","output_modalities":["text"]},
            {"id":"local/nomic-embed-text","architecture":{"modality":"text+image->text"}},
            {"id":"art","architecture":{"modality":"text->image+audio"}},
            {"id":"voice-chat","architecture":{"modality":"text->audio+text"}},
            {"id":"captions","type":"transcription","output_modalities":["text"]}
        ]}""") }.use { server ->
            assertEquals(listOf("local/bge-m3", "local/nomic-embed-text", "voice-chat"), AddressBrain.models(server.base))
        }
    }

    @Test fun missingTypesStillUseTheServiceNameFallback() = runBlocking {
        BrainServer { send("""{"data":[
            {"id":"whisper-1","type":null},{"id":"tts-1","type":" "},
            {"id":"art","type":"image_generation"},{"id":"vectors","type":" Embedding "},
            {"id":"custom","type":null}
        ]}""") }.use { server ->
            assertEquals(listOf("custom"), AddressBrain.models(server.base))
        }
    }

    @Test fun hiddenTextControlsDoNotAppearInModelChoices() = runBlocking {
        BrainServer { send("""{"data":[{"id":"bad\u202ename"},{"id":"bad\u2028name"},
            {"id":"bad\u2029name"},{"id":"Chat 中文"}]}""") }.use { server ->
            assertEquals(listOf("Chat 中文"), AddressBrain.models(server.base))
        }
    }

    @Test fun modelNamesMatchTheSelectionAfterTrimming() = runBlocking {
        BrainServer { send("""{"data":[{"id":" local "},{"id":"local"},{"id":"bad\nname"},
            {"id":" "},{"id":7},null,{"id":"Local"},{"id":"local model"}]}""") }.use { server ->
            assertEquals(listOf("local", "Local", "local model"), AddressBrain.models(server.base))
        }
    }

    @Test fun noUsableChatModelsReportsTheEmptyCatalog() = runBlocking {
        BrainServer { send("""{"data":[{"id":"whisper-1"},{"id":"voice","type":"tts"},
            {"id":"image","type":"openai/image-generations"},{"id":"koboldcpp/inactive"}]}""") }.use { server ->
            assertTrue(down { AddressBrain.models(server.base) }.contains("Load"))
        }
    }
}
