<img width="1024" height="385" alt="1797676258_44219_78674" src="https://github.com/user-attachments/assets/ff70f8b2-0751-48ef-86f7-8da320c5135c" />
<img width="1024" height="484" alt="1797676021_44219_78674" src="https://github.com/user-attachments/assets/9eb7aa66-35d1-4586-9b15-aeba74852b45" />


Huawei CPE Band Manager
🇮🇹 Italiano
Descrizione del progetto

Cos'è? Un bookmarklet JavaScript pensato per i router Huawei 5G/4G (serie CPE Win, H352, B818 e simili). Mostra statistiche dettagliate sul segnale e permette di forzare bande di frequenza normalmente nascoste nell'interfaccia web (WebUI) standard.

Come funziona

Chiamate dirette alle API: il router comunica con il browser tramite richieste HTTP GET/POST verso endpoint specifici (ad es. /api/net/net-mode e /api/device/signal). Lo script le invia direttamente, aggirando i limiti dell'interfaccia grafica.
Maschere di bit: Huawei rappresenta le bande con un numero esadecimale. Lo script converte le tue selezioni (ad es. B1, B3, n78) nella maschera corrispondente, che il firmware del modem sa interpretare.
Token CSRF: prima di ogni comando di modifica, lo script ottiene dal router il token di sicurezza (__RequestVerificationToken), così la richiesta viene accettata.
Lettura XML: i dati del segnale (RSRP, SINR, PCI, ecc.) vengono ricavati dalle risposte XML del router e aggiornati ogni 2 secondi.
Come usarlo
Copia il codice: copia tutto il codice che inizia con javascript:.
Crea un segnalibro: nel browser (Chrome, Firefox, Edge) aggiungi un nuovo segnalibro.
Modifica l'URL: scegli un nome (ad es. "Band Manager") e incolla il codice copiato nel campo URL/Indirizzo.
Avvia: apri la pagina di gestione del router (ad es. 192.168.8.1 o 192.168.1.1), accedi e clicca sul segnalibro. Il pannello compare subito in alto nella pagina.

🇬🇧 English
Project description

What is this? A JavaScript bookmarklet built for Huawei 5G/4G routers (CPE Win series, H352, B818 and similar). It shows detailed signal statistics and lets you force specific frequency bands that the standard web interface (WebUI) normally hides.

How it works

Direct API calls: the router talks to the browser through HTTP GET/POST requests to specific endpoints (e.g. /api/net/net-mode and /api/device/signal). The script calls them directly, bypassing the limits of the graphical interface.
Bitmasking: Huawei represents bands as a hexadecimal number. The script converts your selections (e.g. B1, B3, n78) into the matching bitmask, which the modem firmware understands.
CSRF token: before each change command, the script gets the security token (__RequestVerificationToken) from the router, so the request is accepted.
XML parsing: signal data (RSRP, SINR, PCI, etc.) is read from the router's XML responses and refreshed every 2 seconds.
How to use it
Copy the code: copy the entire code that starts with javascript:.
Create a bookmark: in your browser (Chrome, Firefox, Edge), add a new bookmark.
Set the URL: pick a name (e.g. "Band Manager") and paste the copied code into the URL/Address field.
Run it: open your router's web interface (e.g. 192.168.8.1 or 192.168.1.1), log in, then click the bookmark. The panel appears right away at the top of the page.
