# Huawei CPE Band Manager

[🇮🇹 Italiano](#-italiano) · [🇬🇧 English](#-english)

---

## 🇮🇹 Italiano

Applicazione desktop in Python per i router Huawei 5G/4G (serie CPE, come l'H352-381). Mostra il segnale in tempo reale, permette di scegliere le bande, registra celle e traffico e può riavviare il router da sola.

<img width="1368" alt="Finestra principale" src="https://github.com/user-attachments/assets/4f119d17-548e-46a7-8555-43a249824e04" />

### Accesso al router

- Login e logout con indirizzo e password.
- La password può essere ricordata (salvata **in chiaro**).
- Se la sessione cade, rientra da sola, con un massimo di 3 tentativi.

### Segnale e informazioni

- RSRP, RSRQ e SINR di 4G e 5G, con barre colorate e giudizio di qualità. Anche l'icona della finestra cambia in base al segnale.
- Modello, antenne, firmware, hardware e IMEI.
- eNB, cella, PCI e bande attive. L'eNB è cliccabile e apre la mappa di LTEItaly.
- **HIDE / SHOW** nasconde o mostra i dati sensibili.

| SINR | Giudizio |
|---|---|
| oltre 20 dB | eccellente |
| da 13 a 20 dB | buono |
| da 0 a 13 dB | discreto |
| sotto 0 dB | scarso |

### Bande

- Selezione delle bande 4G e 5G con pulsanti o a mano, più le scorciatoie **N78**, **4G** e **AUTO**.
- Se dopo **SET** non c'è segnale entro 60 secondi, ripristina la configurazione precedente. **UNDO** lo fa a mano.
- **SUGGEST** propone le bande in base al segnale.
- Fino a 12 preset salvati.

### Grafici del segnale

Il pulsante **CHARTS** mostra RSRP e SINR di 4G e 5G su 10 minuti, 1 ora o 6 ore. Le linee tratteggiate indicano i cambi di cella o banda.

<img width="1368" alt="Grafici del segnale" src="https://github.com/user-attachments/assets/713dd6d0-b3dd-4df8-aede-e8a16ed4d4be" />

### Grafici del traffico

Il pulsante **TRAFFIC** mostra il traffico del router:

- **Download** e **upload** in MB/s, con valore attuale, media e picco.
- Finestre di 1 minuto, 10 minuti, 1 ora, 6 ore o 24 ore.
- Dati scaricati, caricati e totali nel periodo scelto, più il totale delle 24 ore.
- Esportazione in **CSV**.

<img width="1367" alt="Grafici del traffico" src="https://github.com/user-attachments/assets/4fe55281-6781-4c39-9b28-a4fcf57c54b2" />

### Registri e avvisi

- Registro dei cambi di cella e banda, con esportazione CSV di celle e segnale.
- **ALARM** avvisa se il SINR resta sotto la soglia scelta.
- **ALERT 5G** avvisa se il 5G sparisce o se la cella cambia troppo spesso.

### Riavvio automatico

Oltre al riavvio manuale (**REBOOT**), **AUTOB** può riavviare il router:

- ogni giorno a un orario fisso;
- per ping alto;
- per mancanza di internet;
- per velocità bassa (il test consuma dati).

<img width="376" alt="Riavvio automatico" src="https://github.com/user-attachments/assets/cb587d87-4157-4a65-a13d-055e66b5609c" />

> ⚠️ Il riavvio automatico avviene **senza chiedere conferma** e l'applicazione deve restare aperta (anche ridotta a icona).

- La fascia oraria vale solo per i riavvii da guasto, non per quello giornaliero.
- Dopo un riavvio, quelli da guasto aspettano 30 minuti.
- Al massimo 4 riavvii da guasto in 24 ore.

### Altro

- **AI** prepara un resoconto del segnale da incollare in una chat.
- **OOKLA** apre il [test di velocità](https://fibra.click/speedtest/).
- **RESET** ripristina allarmi, dati nascosti e riavvio automatico, con conferma.

### Avvio

Serve Python 3 con Tkinter.

```bash
python3 NOME_FILE.py
```

### Versione bookmarklet

C'è anche la versione da usare nel browser, senza installare niente.

<img width="1024" alt="Bookmarklet 1" src="https://github.com/user-attachments/assets/ff70f8b2-0751-48ef-86f7-8da320c5135c" />
<img width="1024" alt="Bookmarklet 2" src="https://github.com/user-attachments/assets/9eb7aa66-35d1-4586-9b15-aeba74852b45" />

1. Copia tutto il contenuto di `bookmarklet.txt`, che inizia con `javascript:`.
2. Crea un segnalibro e incolla il codice nel campo URL.
3. Apri la pagina del router, accedi e clicca sul segnalibro.

### Avvertenze

- Forzare le bande sbagliate può far perdere la connessione. Il ripristino automatico richiede che l'applicazione resti aperta fino alla fine della verifica.
- Con "remember password" la password del router è salvata **in chiaro**: usalo solo su un computer di cui ti fidi.
- Lo strumento è fornito così com'è, senza garanzie, e non è affiliato a Huawei.

### Licenza

MIT, vedi il file [LICENSE](LICENSE).

---

## 🇬🇧 English

A Python desktop application for Huawei 5G/4G routers (CPE series, such as the H352-381). It shows the live signal, lets you choose bands, logs cells and traffic, and can reboot the router on its own.

<img width="1368" alt="Main window" src="https://github.com/user-attachments/assets/4f119d17-548e-46a7-8555-43a249824e04" />

### Router access

- Login and logout with address and password.
- The password can be remembered (stored in **plain text**).
- If the session drops, it logs in again, with up to 3 attempts.

### Signal and information

- 4G and 5G RSRP, RSRQ and SINR, with colored bars and a quality rating. The window icon also changes with the signal.
- Model, antennas, firmware, hardware and IMEI.
- eNB, cell, PCI and active bands. Clicking the eNB opens the LTEItaly map.
- **HIDE / SHOW** hides or shows sensitive data.

| SINR | Rating |
|---|---|
| above 20 dB | excellent |
| 13 to 20 dB | good |
| 0 to 13 dB | fair |
| below 0 dB | poor |

### Bands

- Pick 4G and 5G bands with buttons or by typing, plus the **N78**, **4G** and **AUTO** shortcuts.
- If there is no signal within 60 seconds after **SET**, the previous configuration is restored. **UNDO** does it manually.
- **SUGGEST** proposes bands based on the signal.
- Up to 12 saved presets.

### Signal charts

The **CHARTS** button shows 4G and 5G RSRP and SINR over 10 minutes, 1 hour or 6 hours. Dashed lines mark cell or band changes.

<img width="1368" alt="Signal charts" src="https://github.com/user-attachments/assets/713dd6d0-b3dd-4df8-aede-e8a16ed4d4be" />

### Traffic charts

The **TRAFFIC** button shows the router traffic:

- **Download** and **upload** in MB/s, with current, average and peak values.
- Windows of 1 minute, 10 minutes, 1 hour, 6 hours or 24 hours.
- Data downloaded, uploaded and total for the selected window, plus the 24-hour total.
- **CSV** export.

<img width="1367" alt="Traffic charts" src="https://github.com/user-attachments/assets/4fe55281-6781-4c39-9b28-a4fcf57c54b2" />

### Logs and alerts

- Log of cell and band changes, with CSV export of cells and signal.
- **ALARM** warns when the SINR stays below the chosen threshold.
- **ALERT 5G** warns when 5G disappears or the cell changes too often.

### Automatic reboot

Besides the manual **REBOOT**, **AUTOB** can reboot the router:

- every day at a set time;
- on high ping;
- when there is no internet;
- on low speed (the test uses data).

<img width="376" alt="Automatic reboot" src="https://github.com/user-attachments/assets/cb587d87-4157-4a65-a13d-055e66b5609c" />

> ⚠️ Automatic reboots happen **without asking**, and the application must stay open (minimized is fine).

- The allowed hours apply to fault reboots only, not to the daily one.
- Fault reboots wait 30 minutes after the last reboot.
- At most 4 fault reboots in 24 hours.

### Other

- **AI** prepares a signal report to paste into a chat.
- **OOKLA** opens the [speed test](https://fibra.click/speedtest/).
- **RESET** restores alarms, hidden data and automatic reboot, after a confirmation.

### Running it

Requires Python 3 with Tkinter.

```bash
python3 NOME_FILE.py
```

### Bookmarklet version

There is also a version that runs in the browser, with nothing to install.

<img width="1024" alt="Bookmarklet 1" src="https://github.com/user-attachments/assets/ff70f8b2-0751-48ef-86f7-8da320c5135c" />
<img width="1024" alt="Bookmarklet 2" src="https://github.com/user-attachments/assets/9eb7aa66-35d1-4586-9b15-aeba74852b45" />

1. Copy the whole content of `bookmarklet.txt`, which starts with `javascript:`.
2. Create a bookmark and paste the code into the URL field.
3. Open the router page, log in and click the bookmark.

### Warnings

- Forcing the wrong bands can drop your connection. The automatic rollback needs the application to stay open until the check is finished.
- With "remember password" the router password is stored in **plain text**: use it only on a computer you trust.
- The tool is provided as is, without warranty, and is not affiliated with Huawei.

### License

MIT, see the [LICENSE](LICENSE) file.
