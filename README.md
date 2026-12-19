<img width="1024" height="385" alt="1797676258_44219_78674" src="https://github.com/user-attachments/assets/ff70f8b2-0751-48ef-86f7-8da320c5135c" />
<img width="1024" height="484" alt="1797676021_44219_78674" src="https://github.com/user-attachments/assets/9eb7aa66-35d1-4586-9b15-aeba74852b45" />

# Huawei CPE Band Manager

[🇮🇹 Italiano](#-italiano) · [🇬🇧 English](#-english)

---

## 🇮🇹 Italiano

### Descrizione del progetto

**Cos'è?**

Un bookmarklet JavaScript pensato per i router Huawei 5G/4G (serie CPE Win, H352, B818 e simili).\
Mostra statistiche dettagliate sul segnale e permette di forzare bande di frequenza normalmente nascoste nell'interfaccia web (WebUI) standard.

**Come funziona**
- **Chiamate dirette alle API**: il router comunica con il browser tramite richieste HTTP GET/POST verso endpoint specifici (ad es. `/api/net/net-mode` e `/api/device/signal`).\
  Lo script le invia direttamente, aggirando i limiti dell'interfaccia grafica.
- **Maschere di bit**: Huawei rappresenta le bande con un numero esadecimale.\
  Lo script converte le tue selezioni (ad es. B1, B3, n78) nella maschera corrispondente, che il firmware del modem sa interpretare.
- **Token CSRF**: prima di ogni comando di modifica, lo script ottiene dal router il token di sicurezza (`__RequestVerificationToken`), così la richiesta viene accettata.
- **Lettura XML**: i dati del segnale (RSRP, SINR, PCI, ecc.) vengono ricavati dalle risposte XML del router e aggiornati ogni 2 secondi.

### Funzioni

- **Segnale in tempo reale**: RSRP, RSRQ e SINR per 4G e 5G, con barre e giudizio di qualità (eccellente, buono, discreto, scarso).
- **Selezione delle bande**: tocca le bande LTE e NR da usare, oppure scrivile a mano (ad es. `1,3,n78`).\
  Il campo vuoto o `AUTO` ripristina la gestione automatica.
- **SET con ripristino automatico**: dopo la modifica lo script verifica il segnale e, se dopo 60 secondi non c'è, torna alla configurazione precedente.
- **UNDO**: ripristina la configurazione che c'era prima dell'ultimo SET, anche dopo aver ricaricato la pagina.
- **Preset**: pulsanti rapidi (N78, 4G, AUTO) e fino a 12 preset personali con nome.
- **SUGGEST**: propone delle bande in base al segnale attuale (è un'euristica, non un'analisi completa).
- **Grafici**: andamento del segnale in una nuova finestra, su 10 minuti, 1 ora o 6 ore, con le variazioni di cella e banda segnate.
- **Registro delle celle**: elenco dei cambi di eNB, PCI e banda.
- **CSV**: esporta il registro del segnale e quello delle celle.
- **Allarme SINR e allarme 5G**: avvisano quando il SINR resta sotto una soglia, quando il 5G sparisce o quando la cella cambia troppo spesso.
- **Report per l'AI**: apre una finestra con un riepilogo del segnale da copiare e incollare in una chat con un assistente AI.
- **Login e logout**: accesso al router dal pannello, con nuovo accesso automatico se la sessione scade.
- **Altro**: informazioni su modello, antenne, versioni e IMEI, collegamento a Speedtest e riavvio del router.
- **HIDE / SHOW**: nasconde l'IMEI (restano visibili solo le ultime 4 cifre) e sfoca ENB, CELL, PCI e il registro delle celle, utile per gli screenshot.

### Come usarlo

1. **Copia il codice**: apri `bookmarklet.txt` e copia tutto il contenuto, che inizia con `javascript:`.
2. **Crea un segnalibro**: nel browser (Chrome, Firefox, Edge) aggiungi un nuovo segnalibro.
3. **Modifica l'URL**: scegli un nome (ad es. "Band Manager") e incolla il codice copiato nel campo URL/Indirizzo.
4. **Avvia**: apri la pagina di gestione del router (ad es. `192.168.8.1` o `192.168.1.1`), accedi e clicca sul segnalibro.\
   Il pannello compare subito in alto nella pagina.

`java.js` è il codice sorgente leggibile, da modificare se vuoi personalizzare lo script.\
`bookmarklet.txt` è la versione compressa, pronta da incollare nel segnalibro.

### Avvertenze

- Forzare le bande sbagliate può far perdere la connessione.\
  Il ripristino automatico funziona solo se la scheda del browser resta aperta fino alla fine della verifica.
- Se attivi "remember password", la password del router viene salvata **in chiaro** nel browser.\
  Usala solo su un computer di cui ti fidi.
- Lo strumento è fornito così com'è, senza garanzie, e non è affiliato a Huawei.\
  Lo usi a tuo rischio.
- Il collegamento sull'ENB apre una mappa di un sito che copre l'Italia.

### Licenza

MIT, vedi il file [LICENSE](LICENSE).

---

## 🇬🇧 English

### Project description

**What is this?**

A JavaScript bookmarklet built for Huawei 5G/4G routers (CPE Win series, H352, B818 and similar).\
It shows detailed signal statistics and lets you force specific frequency bands that the standard web interface (WebUI) normally hides.

**How it works**
- **Direct API calls**: the router talks to the browser through HTTP GET/POST requests to specific endpoints (e.g. `/api/net/net-mode` and `/api/device/signal`).\
  The script calls them directly, bypassing the limits of the graphical interface.
- **Bitmasking**: Huawei represents bands as a hexadecimal number.\
  The script converts your selections (e.g. B1, B3, n78) into the matching bitmask, which the modem firmware understands.
- **CSRF token**: before each change command, the script gets the security token (`__RequestVerificationToken`) from the router, so the request is accepted.
- **XML parsing**: signal data (RSRP, SINR, PCI, etc.) is read from the router's XML responses and refreshed every 2 seconds.

### Features

- **Live signal**: RSRP, RSRQ and SINR for 4G and 5G, with bars and a quality rating (excellent, good, fair, poor).
- **Band selection**: tap the LTE and NR bands to use, or type them (e.g. `1,3,n78`).\
  An empty field or `AUTO` restores automatic management.
- **SET with automatic rollback**: after a change the script checks the signal and, if there is none after 60 seconds, goes back to the previous configuration.
- **UNDO**: restores the configuration that was active before the last SET, even after reloading the page.
- **Presets**: quick buttons (N78, 4G, AUTO) and up to 12 named presets of your own.
- **SUGGEST**: proposes bands based on the current signal (a heuristic, not a full analysis).
- **Charts**: signal trends in a new window over 10 minutes, 1 hour or 6 hours, with cell and band changes marked.
- **Cell log**: list of eNB, PCI and band changes.
- **CSV**: exports the signal log and the cell log.
- **SINR and 5G alerts**: warn when the SINR stays below a threshold, when 5G disappears, or when the cell changes too often.
- **AI report**: opens a window with a signal summary to copy and paste into an AI assistant chat.
- **Login and logout**: sign in to the router from the panel, with automatic re-login when the session expires.
- **Extras**: model, antennas, versions and IMEI, a Speedtest link and a router reboot.
- **HIDE / SHOW**: hides the IMEI (only the last 4 digits stay visible) and blurs ENB, CELL, PCI and the cell log, handy for screenshots.

### How to use it

1. **Copy the code**: open `bookmarklet.txt` and copy its entire content, which starts with `javascript:`.
2. **Create a bookmark**: in your browser (Chrome, Firefox, Edge), add a new bookmark.
3. **Set the URL**: pick a name (e.g. "Band Manager") and paste the copied code into the URL/Address field.
4. **Run it**: open your router's web interface (e.g. `192.168.8.1` or `192.168.1.1`), log in, then click the bookmark.\
   The panel appears right away at the top of the page.

`java.js` is the readable source code, to edit if you want to customize the script.\
`bookmarklet.txt` is the compressed version, ready to paste into the bookmark.

### Warnings

- Forcing the wrong bands can drop your connection.\
  The automatic rollback only works if the browser tab stays open until the check is finished.
- If you tick "remember password", the router password is stored **in plain text** in the browser.\
  Only use it on a computer you trust.
- The tool is provided as is, without warranty, and is not affiliated with Huawei.\
  Use it at your own risk.
- The ENB link opens a map from a website that covers Italy.

### License

MIT, see the [LICENSE](LICENSE) file.
