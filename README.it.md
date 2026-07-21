# Text to PNG

Una semplice applicazione python con GUI (PyQt6) pensata per trasformare rapidamente un testo con vari effetti in una immagine png. L’immagine generata dal testo può avere uno sfondo  trasparente, così da poter essere facilmente sovrapposta a qualsiasi altra immagine.

## Funzionalità

- WYSIWYG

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

- Font personalizzati: inserisci file `.ttf` nella cartella `fonts/` — appariranno in cima all'elenco dei font automaticamente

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

L'applicazione apre due finestre:

- **Editor di testo** — l'area di modifica principale dove scrivere il testo

- **Pannello di controllo** — finestra strumenti per la formattazione del testo, la selezione dei font e il salvataggio

Seleziona il testo nell'editor, poi applica la formattazione dal pannello di controllo. Clicca **Esporta .png** per salvare il testo come immagine.

## Font Personalizzati

Inserisci file di font (`.ttf`) nella directory `fonts/` del progetto. L'applicazione scansiona questa cartella ricorsivamente all'avvio e aggiunge tutti i font trovati in cima all'elenco di selezione, separati dai font di sistema da una linea orizzontale.

## Internazionalizzazione

Scegli tra **Italiano**, **English** e **Español** usando il menu della lingua nel pannello di controllo. L'interfaccia si aggiorna immediatamente.

## Licenza

GNU General Public License v3.0

