# Text to PNG

Una semplice applicazione python con interfaccia grafica PyQt6 che permette di scrivere un testo e trasformarlo rapidamente in una immagine PNG. Il testo può essere formattato con i principali effetti normalmente presenti nei vari programmi di scrittura. L’immagine generata dal testo può avere uno sfondo  trasparente, così da poter essere facilmente sovrapposta a qualsiasi altra immagine.

## Funzionalità

- WYSIWYG - quello che vedi è quello che ottieni

- Selezione del font con anteprima live (font personalizzati posizionabili nella cartella `fonts/`)

- Formattazione testo: grassetto, corsivo, sottolineato, barrato

- Impostazione della spaziatura fra i caratteri

- Impostazione dell’interlinea

- Impostazione del colore del testo e del colore di evidenziazione

- Impostazione del contorno dei caratteri con larghezza e colore configurabili

- Allineamento testo (sinistra, centro, destra, giustificato)

- Esportazione PNG con sfondo trasparente o colorato

- Salvataggio/caricamento progetto (formato JSON)

- Interfaccia internazionalizzata: Italiano, English, Español

- Font personalizzati: inserisci file `.ttf` o `.otf `nella cartella `fonts/` — appariranno in cima all'elenco dei font automaticamente

## Dipendenze

- Python 3.10+

- PyQt6 \>= 6.5

- Pillow \>= 10.0

## Installazione delle dipendenze

```
pip install -r requirements.txt
```

## Utilizzo

```
python TextToPng.py
```

L'avvio dell’applicazione apre due finestre:

- **Editor di testo** — area dedicata alla selezione e modifica del testo

- **Pannello di controllo** — finestra degli strumenti che permette di applicare al testo selezionato vari effetti, il font e di salvare il testo come PNG o come progetto JSON richiamabile successivamente.

Dopo aver selezionato il testo nell'editor applica la formattazione dal pannello di controllo. Clicca **Esporta .png** per salvare il testo come immagine.

## Font Personalizzati

Inserisci i font (`.ttf` o `.otf`) nella cartella `fonts/` del progetto. L'applicazione scansiona questa cartella all'avvio e aggiunge tutti i font trovati in cima all'elenco di selezione, separati dai font di sistema da una linea orizzontale.

## Internazionalizzazione

Scegli tra **Italiano**, **English** e **Español** usando il menu della lingua nel pannello di controllo. L'interfaccia si aggiorna immediatamente.

## Licenza

GNU General Public License v3.0

