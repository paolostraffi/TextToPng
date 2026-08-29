"""Internationalization strings for SimpleText2Png.
Supported languages: IT (Italian), EN (English), ES (Spanish).
Call set_language(lang_code) to change; use tr(key) to look up a localized string."""


LANGUAGES = {
    "it": {
        "dim": "Dim:",
        "font": "Font:",
        "lingua_interfaccia": "Lingua interfaccia:",
        "interlinea": "Interlinea:",
        "allinea": "Allineamento testo:",
        "align_left": "Sinistra",
        "align_center": "Centro",
        "align_right": "Destra",
        "align_justify": "Giustificato",
        "pad_x": "Pad X:",
        "pad_y": "Pad Y:",
        "mostra_righelli": "Mostra righelli",
        "spaziatura": "Spaziatura:",
        "label_sfondo": "Colore sfondo:",
        "trasparente": "Trasparente",
        "colore_sfondo": "Colorato",
        "scegli_sfondo": "Scegli colore",
        "salva_json": "Salva .json",
        "carica_json": "Carica .json",
        "esporta_png_btn": "Esporta .png",
        "colore_testo": "Colore del Testo",
        "btn_colore_testo": "Colore testo",
        "colore_evidenziazione": "Colore Evidenziazione",
        "btn_evidenziazione": "Evidenziazione",
        "colore_outline": "Colore Outline",
        "chk_outline": "Contorno",
        "btn_colore_contorno": "Colore contorno",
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
        "font": "Font:",
        "lingua_interfaccia": "UI Language:",
        "interlinea": "Line height:",
        "allinea": "Text alignment:",
        "align_left": "Left",
        "align_center": "Center",
        "align_right": "Right",
        "align_justify": "Justify",
        "pad_x": "Pad X:",
        "pad_y": "Pad Y:",
        "mostra_righelli": "Show rulers",
        "spaziatura": "Spacing:",
        "label_sfondo": "Background color:",
        "trasparente": "Transparent",
        "colore_sfondo": "Colored",
        "scegli_sfondo": "Choose color",
        "salva_json": "Save .json",
        "carica_json": "Load .json",
        "esporta_png_btn": "Export .png",
        "colore_testo": "Text Color",
        "btn_colore_testo": "Text Color",
        "colore_evidenziazione": "Highlight Color",
        "btn_evidenziazione": "Highlight",
        "colore_outline": "Outline Color",
        "chk_outline": "Outline",
        "btn_colore_contorno": "Outline Color",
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
        "font": "Fuente:",
        "lingua_interfaccia": "Idioma de interfaz:",
        "interlinea": "Interlinea:",
        "allinea": "Alineación de texto:",
        "align_left": "Izquierda",
        "align_center": "Centro",
        "align_right": "Derecha",
        "align_justify": "Justificado",
        "pad_x": "Pad X:",
        "pad_y": "Pad Y:",
        "mostra_righelli": "Mostrar reglas",
        "spaziatura": "Espaciado:",
        "label_sfondo": "Color de fondo:",
        "trasparente": "Transparente",
        "colore_sfondo": "Colorido",
        "scegli_sfondo": "Elegir color",
        "salva_json": "Guardar .json",
        "carica_json": "Cargar .json",
        "esporta_png_btn": "Exportar .png",
        "colore_testo": "Color del texto",
        "btn_colore_testo": "Color texto",
        "colore_evidenziazione": "Color de resalte",
        "btn_evidenziazione": "Resalte",
        "colore_outline": "Color del contorno",
        "chk_outline": "Contorno",
        "btn_colore_contorno": "Color contorno",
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
