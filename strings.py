LANGUAGES = {
    "it": {
        "dim": "Dim:",
        "interlinea": "Interlinea:",
        "allinea": "Allinea:",
        "pad_x": "Pad X:",
        "pad_y": "Pad Y:",
        "spaziatura": "Spaziatura:",
        "applica": "Applica",
        "rimuovi": "Rimuovi",
        "trasparente": "Trasparente",
        "colore_sfondo": "Colore Sfondo:",
        "scegli_sfondo": "Scegli Sfondo",
        "salva": "Salva",
        "salva_json": "Salva .json",
        "carica": "Carica",
        "carica_json": "Carica .json",
        "esporta_png": "Esporta PNG",
        "esporta_png_btn": "Esporta .png",
        "colore_testo": "Colore del Testo",
        "colore_evidenziazione": "Colore Evidenziazione",
        "colore_outline": "Colore Outline",
        "sfondo_png": "Sfondo del PNG",
        "salva_progetto": "Salva Progetto",
        "salva_png": "Salva PNG",
        "carica_progetto": "Carica Progetto",
        "errore": "Errore",
        "impossibile_salvare": "Impossibile salvare:",
        "impossibile_leggere": "Impossibile leggere il file:",
        "avviso": "Avviso",
        "file_salvato": "File salvato in:\n{path}\n\nImpossibile aprirlo automaticamente.",
    },
    "en": {
        "dim": "Size:",
        "interlinea": "Line height:",
        "allinea": "Align:",
        "pad_x": "Pad X:",
        "pad_y": "Pad Y:",
        "spaziatura": "Spacing:",
        "applica": "Apply",
        "rimuovi": "Remove",
        "trasparente": "Transparent",
        "colore_sfondo": "Background Color:",
        "scegli_sfondo": "Choose BG",
        "salva": "Save",
        "salva_json": "Save .json",
        "carica": "Load",
        "carica_json": "Load .json",
        "esporta_png": "Export PNG",
        "esporta_png_btn": "Export .png",
        "colore_testo": "Text Color",
        "colore_evidenziazione": "Highlight Color",
        "colore_outline": "Outline Color",
        "sfondo_png": "PNG Background",
        "salva_progetto": "Save Project",
        "salva_png": "Save PNG",
        "carica_progetto": "Load Project",
        "errore": "Error",
        "impossibile_salvare": "Cannot save:",
        "impossibile_leggere": "Cannot read file:",
        "avviso": "Warning",
        "file_salvato": "File saved to:\n{path}\n\nCannot open automatically.",
    },
    "es": {
        "dim": "Tam:",
        "interlinea": "Interlinea:",
        "allinea": "Alinear:",
        "pad_x": "Pad X:",
        "pad_y": "Pad Y:",
        "spaziatura": "Espaciado:",
        "applica": "Aplicar",
        "rimuovi": "Quitar",
        "trasparente": "Transparente",
        "colore_sfondo": "Color de fondo:",
        "scegli_sfondo": "Elegir fondo",
        "salva": "Guardar",
        "salva_json": "Guardar .json",
        "carica": "Cargar",
        "carica_json": "Cargar .json",
        "esporta_png": "Exportar PNG",
        "esporta_png_btn": "Exportar .png",
        "colore_testo": "Color del texto",
        "colore_evidenziazione": "Color de resalte",
        "colore_outline": "Color del contorno",
        "sfondo_png": "Fondo del PNG",
        "salva_progetto": "Guardar proyecto",
        "salva_png": "Guardar PNG",
        "carica_progetto": "Cargar proyecto",
        "errore": "Error",
        "impossibile_salvare": "No se puede guardar:",
        "impossibile_leggere": "No se puede leer el archivo:",
        "avviso": "Aviso",
        "file_salvato": "Archivo guardado en:\n{path}\n\nNo se puede abrir automáticamente.",
    },
}

LANG_NAMES = {"it": "Italiano", "en": "English", "es": "Español"}

_current_lang = "it"


def set_language(lang: str):
    global _current_lang
    if lang in LANGUAGES:
        _current_lang = lang


def tr(key: str, **kwargs) -> str:
    s = LANGUAGES.get(_current_lang, LANGUAGES["it"]).get(key, key)
    if kwargs:
        s = s.format(**kwargs)
    return s
