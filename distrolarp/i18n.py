"""Tiny gettext-style translation: English source strings, one dict per language.

Language: saved setting > $DISTROLARP_LANG > $LC_ALL / $LC_MESSAGES / $LANG > English.
To add a language, add a dict below and an entry in LANGUAGES.
"""
import os

LANGUAGES = {"en": "English", "ru": "Русский"}
_lang = "en"

RU = {
    " chars": " симв.",
    "(The ASCII converter needs Pillow: python-pillow / python3-pil.)":
        "(Для ASCII-конвертера нужен Pillow: python-pillow / python3-pil.)",
    "(really {})": "(на самом деле {})",
    "(was {})": "(было {})",
    "Add a picture (PNG, JPG, WebP…). It is copied to {}.": "Добавь картинку (PNG, JPG, WebP…). Она скопируется в {}.",
    "Add graphics card": "Добавить видеокарту",
    "Add picture…": "Добавить картинку…",
    "All files": "Все файлы",
    "Also: {}": "Также: {}",
    "Apply": "Применить",
    "Apply to": "Где применить",
    "Brightness:": "Яркость:",
    "Hardware and package fields: up to 96 characters, no { }":
        "Поля железа и пакетов: до 96 символов, без { }",
    "Add monitor": "Добавить монитор",
    "Monitors:": "Мониторы:",
    "Remove this monitor": "Убрать этот монитор",
    "empty = real monitor": "пусто = настоящий монитор",
    "empty = real": "пусто = настоящие",
    "Packages:": "Пакеты:",
    "fastfetch only. Filled in with your real package count and the picked distro's package manager, "
    "e.g. “1852 (emerge)”.":
        "Только для fastfetch. Подставляется настоящее число пакетов и пакетный менеджер выбранного "
        "дистрибутива, например «1852 (emerge)».",
    "CPU:": "Процессор:",
    "Changes the actual hostname: shell prompt, KDE Connect, name on the network.\n"
    "“Restore system” puts the previous name back.":
        "Меняет настоящий hostname: промпт терминала, KDE Connect, имя в сети.\n"
        "«Вернуть систему» вернёт прежнее имя.",
    "Choose a picture": "Выбери картинку",
    "Colour:": "Цвет:",
    "Contrast:": "Контраст:",
    "Could not open the picture: {}": "Не получилось открыть картинку: {}",
    "Could not read the logo list from fastfetch {}.": "Не удалось прочитать список логотипов из fastfetch {}.",
    "Delete": "Удалить",
    "Delete {} from {}?": "Удалить {} из {}?",
    "Distro name:": "Название дистрибутива:",
    "Distro name: up to 64 characters: Latin letters, digits, space and . _ + ( ) / : , ! & -":
        "Название: до 64 символов: латиница, цифры, пробел и . _ + ( ) / : , ! & -",
    "Distros": "Дистрибутивы",
    "Error ({})": "Ошибка ({})",
    "Graphics cards:": "Видеокарты:",
    "Hostname:": "Имя компьютера (hostname):",
    "Hostname: up to 63 characters: Latin letters, digits and “-” (not first or last)":
        "Имя компьютера: до 63 символов: латиница, цифры и «-» (не в начале и не в конце)",
    "Images": "Картинки",
    "Invert brightness": "Инвертировать яркость",
    "Kernel:": "Ядро:",
    "Kernel: up to 64 characters: Latin letters, digits, space and . _ + ~ # : ( ) -":
        "Ядро: до 64 символов: латиница, цифры, пробел и . _ + ~ # : ( ) -",
    "Language (restarts the window)": "Язык (окно перезапустится)",
    "Memory (total):": "Оперативка (всего):",
    "My pictures": "Свои картинки",
    "Nerd Font icon in front of “OS” (only if your config's OS key has one)":
        "Иконка Nerd Font перед «OS» (если она есть в ключе OS твоего конфига)",
    "Now": "Сейчас",
    "OS line icon:": "Иконка строки OS:",
    "Only NAME, PRETTY_NAME, LOGO, DISTRIB_ID and DISTRIB_DESCRIPTION change.\n"
    "ID stays as it is, so package managers and other tools keep working.\n"
    "The new name shows up in system settings, hostnamectl and so on.":
        "Меняются только NAME, PRETTY_NAME, LOGO, DISTRIB_ID и DISTRIB_DESCRIPTION.\n"
        "ID остаётся прежним, поэтому пакетные менеджеры и другие программы работают как раньше.\n"
        "Новое имя видно в настройках системы, hostnamectl и т. д.",
    "Ready-made text art, printed as is (file-raw).": "Готовый текстовый арт, показывается как есть (file-raw).",
    "Real hostname: hostnamectl (password)": "Имя компьютера в системе: hostnamectl (нужен пароль)",
    "Remove this card": "Убрать эту видеокарту",
    "Restore fastfetch": "Вернуть fastfetch",
    "Restore system": "Вернуть систему",
    "Search distros…": "Поиск дистрибутива…",
    "Several cards are shown as “GPU 1”, “GPU 2”…, like real fastfetch does":
        "Несколько карт покажутся как «GPU 1», «GPU 2»…, как у настоящего fastfetch",
    "Show as:": "Показывать как:",
    "Style:": "Стиль:",
    "Text art": "Текстовый арт",
    "The picture becomes coloured text that works in any terminal. On Apply the art is saved next to it as "
    "logo/<name>.<style>.txt":
        "Картинка превращается в цветной текст и работает в любом терминале. При «Применить» арт "
        "сохранится рядом: logo/<имя>.<стиль>.txt",
    "The terminal draws the real picture. If yours shows nothing, pick sixel, chafa or ASCII art. "
    "The preview shows the picture itself.":
        "Терминал сам рисует картинку. Если у тебя ничего не видно, выбери sixel, chafa или ASCII-арт. "
        "В превью показана сама картинка.",
    "Type a hostname or untick “Real hostname”": "Впиши имя компьютера или сними галочку hostnamectl",
    "What fastfetch prints after the “@” in the title line": "То, что fastfetch пишет после «@» в заголовке",
    "Whole system: /etc/os-release and /etc/lsb-release (password)":
        "Вся система: /etc/os-release и /etc/lsb-release (нужен пароль)",
    "Width:": "Ширина:",
    "default": "по умолчанию",
    "driver: empty = real": "драйвер: пусто = настоящий",
    "empty = real ({})": "пусто = настоящий ({})",
    "empty = real graphics card": "пусто = настоящая видеокарта",
    "empty = real hostname": "пусто = настоящее имя компьютера",
    "empty = real kernel ({})": "пусто = настоящее ядро ({})",
    "fastfetch only. A size (“64 GiB”, “1 TiB”) keeps used memory live and computes the total and "
    "percentage from the fake size. Any other text is shown as is.":
        "Только для fastfetch. Размер («64 GiB», «1 TiB»): занятая память остаётся живой, а объём и "
        "процент считаются от выдуманного. Любой другой текст покажется как есть.",
    "fastfetch only: the real kernel release (uname -r) can't be changed without rebuilding the kernel":
        "Только для fastfetch: настоящее ядро (uname -r) без пересборки не подменить",
    "fastfetch only: the system reads hardware from /proc and PCI, that can't be faked":
        "Только для fastfetch: система берёт железо из /proc и PCI, его не подменить",
    "fastfetch was not found. Install it first.": "fastfetch не найден. Сначала установи его.",
    "fastfetch {} is older than {}; some lines may not look right.":
        "fastfetch {} старше {}, некоторые строки могут выглядеть неправильно.",
    "fastfetch: logo, OS, kernel, hardware, packages and hostname (no password)":
        "fastfetch: логотип, OS, ядро, железо, пакеты и имя компьютера (без пароля)",
    "host": "хост",
    "pkexec (polkit) is needed for system-wide changes.": "Для изменений в системе нужен pkexec (polkit).",
    "system": "система",
    "{} is the current fastfetch logo. Pick another logo first.":
        "{} сейчас стоит логотипом fastfetch. Сначала выбери другой логотип.",
    # combo labels (passed through tr() via variables)
    "ASCII art (converter, works in any terminal)": "ASCII-арт (конвертер, работает везде)",
    "Image: kitty graphics protocol (kitty, Konsole, WezTerm, Ghostty)":
        "Картинка: kitty-протокол (kitty, Konsole, WezTerm, Ghostty)",
    "Image: sixel (foot, Konsole, xterm -ti vt340, WezTerm)": "Картинка: sixel (foot, Konsole, xterm -ti vt340, WezTerm)",
    "chafa symbols (fastfetch draws them itself)": "Символы chafa (fastfetch рисует сам)",
    "ASCII ( .:-=+*#%@)": "ASCII ( .:-=+*#%@)",
    "ASCII, detailed (70 characters)": "ASCII детальный (70 символов)",
    "Half blocks ▀ (most detail, colour)": "Полублоки ▀ (больше всего деталей, цветные)",
    "Braille ⣿ (dots)": "Брайль ⣿ (точки)",
    "24-bit (exact colours)": "24-bit (точные цвета)",
    "256 colours": "256 цветов",
    "No colour": "Без цвета",
}
_TABLES = {"ru": RU}


def _from_env():
    v = os.environ.get("DISTROLARP_LANG")
    if v:
        return v
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        v = os.environ.get(var)
        if v:
            return v
    return "en"


def setup(saved=None):
    global _lang
    code = (saved or _from_env()).split(".")[0].split("_")[0].lower()
    _lang = code if code in LANGUAGES else "en"
    return _lang


def current():
    return _lang


def tr(s):
    return _TABLES.get(_lang, {}).get(s, s)
