# Signed releases

This page is for the owner of TerpPilot. Everything on it is built and **switched off**: until you do a step, releases go out exactly as before. The steps are in order, and each one works without the next.

| | What it gives people | Costs | Your time | Then you wait |
|---|---|---|---|---|
| 1. GitHub | Only you can make a release, and anybody can check where it was built | nothing | 10 minutes | no |
| 2. Your own key | "Update yourself" takes nothing that you did not sign, even if somebody gets into the GitHub account | nothing | 10 minutes | no |
| 3. Apple | The Mac app opens without **Open Anyway**. Its permissions should then survive updates, after one last yes | $99 a year | about an hour | [mostly a day](https://developer.apple.com/help/account/membership/program-enrollment) |
| 4. Microsoft | Your name under the Windows scripts. **Wait with this until there is an .exe** | $9.99 a month | about an hour | [1 to 30 working days](https://learn.microsoft.com/en-us/azure/artifact-signing/quickstart) |

Your time is a guess. Prices and waits were looked up on 28 December 2026, at the links.

## 1. GitHub

On the project's page, **Settings**:

1. **Rules**, **Rulesets**, **New tag ruleset**. Name it releases, set it to **Active**, add **Repository admin** to the bypass list. Under target tags add the patterns `v*` and `mac-v*`. Tick **Restrict creations**, **Restrict updates** and **Restrict deletions**. From then on nobody else can release, and that includes the Mac releases that MiaAI-Lab made.
2. **Secrets and variables**, **Actions**, **Variables**, **New repository variable**: `ATTEST_RELEASES` with the value `yes`. After the next release anybody can run `gh attestation verify TerpPilot-0.5.1.zip --repo OnlyTerp/TerpPilot`. A copy on somebody else's page fails that.

## 2. Your own key

In the folder that you release from, in PowerShell, by yourself and not through an agent:

1. `.venv\Scripts\python lab\release.py key`. It asks for a passphrase of four words or more, 16 letters at least. Keep that in your password manager. The key goes into `.terppilot-release` in your user folder.
2. `.venv\Scripts\python lab\release.py key E:\folder\spare.pem`, with a USB stick as `E:`. That is the spare. **If both are lost, installed copies can never update themselves again.**
3. Both print a line. Put the two lines into `KEYS` in `src/signed.py`, the first key first, and commit that. An agent may do it: these halves are public.
4. Release as always, with `.venv\Scripts\python lab\release.py`. It now asks for the passphrase, so **no agent can release without you any more**.

A copy takes one more update on the checksum alone, the one that brings the key. After that, every copy checks before it takes an update. It covers "update yourself". The line on the front page and `update.cmd` still go by the checksum alone.

## 3. Apple

1. Join at [developer.apple.com/programs/enroll](https://developer.apple.com/programs/enroll/) as an **individual**, with your legal name and your own card. People will see that name.
2. In Git Bash, in an empty folder outside of the project:

   ```bash
   MSYS2_ARG_CONV_EXCL='*' openssl req -new -newkey rsa:2048 -nodes -keyout mac.key -out mac.csr -subj "/CN=TerpPilot"
   curl -O https://www.apple.com/certificateauthority/DeveloperIDG2CA.cer
   ```

3. At [Certificates](https://developer.apple.com/account/resources/certificates/add) choose **Developer ID Application**, then **G2 Sub-CA** if it asks, and upload `mac.csr`. Save the download in that folder as `mac.cer`.
4. In [App Store Connect](https://appstoreconnect.apple.com/access/integrations/api), **Users and Access**, **Integrations**, make a **Team Key** with the access **Developer**. [An individual key does not work](https://developer.apple.com/documentation/appstoreconnectapi/creating-api-keys-for-app-store-connect-api). Download it into the folder as `notary.p8`, which is possible only once, and keep the page open: it shows the key ID and the issuer ID.
5. On GitHub, **Settings**, **Environments**, **New environment**, called `signing-mac`. Tick **Required reviewers** and add yourself. Leave **Prevent self-review** off. Take the tick away from **Allow administrators to bypass**. Under **Deployment branches and tags** choose the selected ones, and add the **tag** rule `mac-v*`.
6. In the same Git Bash. It asks for a new password, three times the same one, and then for the two IDs:

   ```bash
   openssl x509 -inform DER -in mac.cer -out mac.pem
   openssl x509 -inform DER -in DeveloperIDG2CA.cer -out g2.pem
   openssl pkcs12 -export -keypbe PBE-SHA1-3DES -certpbe PBE-SHA1-3DES -macalg sha1 -inkey mac.key -in mac.pem -certfile g2.pem -out mac.p12
   to="--env signing-mac --repo OnlyTerp/TerpPilot"
   openssl base64 -A -in mac.p12 | gh secret set MAC_CERTIFICATE $to
   gh secret set MAC_CERTIFICATE_PASSWORD $to
   gh secret set NOTARY_KEY $to < notary.p8
   gh secret set NOTARY_KEY_ID $to
   gh secret set NOTARY_ISSUER $to
   ```

7. Put `mac.p12`, its password and `notary.p8` into your password manager, and delete the folder.
8. Add the repository variable `SIGN_MAC` with the value `yes`, as in step 1.

**A Mac release from then on:** put the number into `mac/Support/Info.plist`, commit, then `git tag -a mac-v0.3.0 -m "TerpPilot for Mac 0.3.0"` and `git push origin mac-v0.3.0`. Do not make the release by hand. After the tests GitHub sends you a mail: **Review deployments**, **Approve**. Apple's look takes [mostly under 15 minutes](https://developer.apple.com/documentation/security/customizing-the-notarization-workflow). After the first one, have an agent take **Open Anyway** out of the Mac guides.

## 4. Microsoft

**Not worth it today.** TerpPilot for Windows is scripts and Python, without an .exe. This signs `get.ps1` and the scripts in `src`, but people double-click `install.cmd`, and a .cmd cannot be signed. The warning about a download stays, also [with an .exe until enough people have it](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation).

When you want it:

1. In the [Azure portal](https://portal.azure.com), with a paid subscription. The billing account has to be of the type **Individual**, with the name and address on your ID. Register **Microsoft.CodeSigning** under **Resource providers**, and create an **Artifact Signing** account, **Basic**. It costs from that day on.
2. Give yourself the role **Artifact Signing Identity Verifier**. Under **Identity validations** choose **Individual**, **Public**, and follow it with your ID and phone.
3. Once that is through: **Certificate profiles**, **Public Trust**.
4. In **Microsoft Entra ID**, **App registrations**, make one called TerpPilot releases. Under **Certificates & secrets**, **Federated credentials**, **Other issuer**, with the issuer `https://token.actions.githubusercontent.com` and the subject `repo:OnlyTerp@121772140/TerpPilot@1507798467:environment:signing`. Back in the signing account, under **Access control**, give that app the role **Artifact Signing Certificate Profile Signer**.
5. On GitHub an environment `signing`, as in step 3.5, with the tag rule `v*`. Its secrets: `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`. Its variables: `AZURE_SIGN_ENDPOINT` (for East US `https://eus.codesigning.azure.net/`), `AZURE_SIGN_ACCOUNT`, `AZURE_SIGN_PROFILE`. Then the repository variable `SIGN_WINDOWS` with the value `yes`. Each release waits for your click from then on.

## Something goes wrong

- **Switch a part off:** set its variable to `no`, and run the failed release again. Your own key cannot be switched off, because the copies that are out there want it.
- **The key is lost or somebody has it:** make a new one, put it into `KEYS` instead of the old one, keep the spare there, and release with the spare: `$env:TERPPILOT_RELEASE_KEY = 'E:\folder\spare.pem'`.
- **Apple's certificate got out:** revoke it on Apple's page. Then the copies signed with it no longer open.

## What else there is

| | Costs | Why not |
|---|---|---|
| [SignPath Foundation](https://signpath.org/terms.html) | nothing | For open source. Their name is shown, not yours. Every signed file needs a product name and version inside, which a script has not. **Ask them first once there is an .exe** |
| [Certum Open Source](https://certum.store/open-source-code-signing-on-simplysign.html) | $58 | A code from your phone for the signing, so GitHub cannot do it alone |
| [A certificate from another company](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options) | $150 to $300 a year, with the stricter check $400 and more | Windows warns just as long as with Microsoft's own |
| [Microsoft Store](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options) | nothing | No warning at all, but TerpPilot would have to become an MSIX package first |
