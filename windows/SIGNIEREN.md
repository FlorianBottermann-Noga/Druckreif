# Installer signieren

Ohne Signatur warnt Windows beim Installieren („Der Computer wurde durch
Windows geschützt“, SmartScreen). Mit einer Signatur steht dein Name als
Herausgeber im Installationsfenster, und Windows weiß, dass der Installer
seit dem Bau nicht verändert wurde.

Der Bau auf GitHub ist dafür vorbereitet. Er signiert Druckreif.exe und
Druckreif-Setup.exe, prüft die Signatur und gibt erst dann frei. Solange
nichts eingerichtet ist, baut er wie bisher ohne Signatur.

Seit Juni 2023 muss der Schlüssel eines Signaturzertifikats auf einem
Hardware-Schlüssel oder in einem Cloud-Dienst liegen. Eine Zertifikatsdatei
(.pfx), die man einfach in GitHub hinterlegt, gibt es für neue Zertifikate
nicht mehr. Deshalb nutzt der Bau einen der beiden Cloud-Dienste.

## Welcher Weg passt

| | Azure Artifact Signing (Microsoft) | SSL.com eSigner |
|---|---|---|
| Für wen | Firmen und – nach Auskunft von Microsoft – eingetragene Einzelunternehmen in der EU. Privatpersonen nur in den USA und Kanada. | Auch Privatpersonen (Zertifikat „IV“ auf deinen Namen) |
| Kosten | Monatlich, günstig (Basis-Tarif) | Zertifikat pro Jahr plus eSigner-Abo |
| Name im Installer | Name der Firma | Dein Name |

Die Bedingungen ändern sich: prüfe sie vor dem Kauf auf den Seiten der Anbieter.
SmartScreen lernt einen neuen Herausgeber erst mit der Zeit kennen. In den
ersten Wochen kann die Warnung trotz Signatur noch erscheinen.

## Einrichten

In GitHub unter **Settings → Secrets and variables → Actions** des
Repositorys Druckreif.

### Azure Artifact Signing

1. Im Azure-Portal ein Artifact-Signing-Konto anlegen, die Identität prüfen
   lassen und ein Zertifikatprofil („Public Trust“) erstellen.
2. Eine App-Registrierung mit föderierter Anmeldung für GitHub Actions
   anlegen und ihr die Rolle „Artifact Signing Certificate Profile Signer“
   auf dem Konto geben. Ein Passwort braucht es dafür nicht. Gebaut wird aus
   `main` und aus den Arbeitszweigen: entweder ein Eintrag mit dem Muster
   `repo:FlorianBottermann-Noga/Druckreif:ref:refs/heads/*` (flexible
   föderierte Anmeldung) oder je Zweig ein eigener Eintrag.
3. Secrets: `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`.
4. Variablen: `SIGNATUR_ENDPUNKT` (z. B. `https://weu.codesigning.azure.net/`),
   `SIGNATUR_KONTO`, `SIGNATUR_PROFIL` – und zuletzt `SIGNATUR` = `azure`.

### SSL.com eSigner

1. Ein Code-Signing-Zertifikat mit eSigner-Abo kaufen und die Identität
   bestätigen lassen.
2. Im SSL.com-Konto die automatische Signatur einrichten und das
   TOTP-Geheimnis notieren.
3. Secrets: `ES_USERNAME`, `ES_PASSWORD`, `ES_CREDENTIAL_ID`, `ES_TOTP_SECRET`.
4. Variable: `SIGNATUR` = `sslcom`.

Danach signiert jeder Bau. Die Zusammenfassung des Laufs nennt den
Herausgeber. Schlägt die Signatur fehl, gibt GitHub den Stand nicht frei –
installierte Programme bleiben dann auf dem letzten Stand.

Nicht signiert wird das Deinstallationsprogramm, das Inno Setup bei der
Installation anlegt. Windows warnt dort nicht, weil es aus den
Einstellungen gestartet wird.
