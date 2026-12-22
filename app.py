import streamlit as st
import yaml
import json
import re
from pathlib import Path
from datetime import datetime

# --- KONFIGURÁCIÓ ---
st.set_page_config(
    page_title="Keresztény Teológiai Könyvtár & Vita",
    page_icon="📖",
    layout="wide"
)

BOOKS_DIR = Path("data/books")
DEBATES_FILE = Path("data/debates.json")

# --- ADATKEZELŐ FÜGGVÉNYEK ---
def init_storage():
    """Létrehozza a mappákat és két minta könyvet, ha még üres a könyvtár."""
    BOOKS_DIR.mkdir(parents=True, exist_ok=True)
    if not DEBATES_FILE.exists():
        with open(DEBATES_FILE, "w", encoding="utf-8") as f:
            json.dump({}, f, ensure_ascii=False, indent=2)

    if not list(BOOKS_DIR.glob("*.md")):
        sample_1 = (
            "---\n"
            "id: macarthur_evangelium\n"
            'title: "Az evangélium Jézus szerint"\n'
            'author: "John MacArthur"\n'
            'tradition: "Református / Cesszacionista"\n'
            "year: 1988\n"
            'topics: ["Üdvösség", "Megtérés", "Tanítványság", "Kegyelem és cselekedetek"]\n'
            'bible_anchors: ["Máté 7:21-23", "Lukács 9:23", "Jakab 2:14-26", "Róma 10:9"]\n'
            "---\n\n"
            "### KIVONAT\n"
            "MacArthur arra a jelenségre reagál, amelyet \"könnyű hitnek\" (easy believism) nevez: miszerint elég pusztán intellektuálisan elfogadni Jézust mint Megváltót, anélkül, hogy az ember alávetné magát neki mint Úrnak.\n\n"
            "* **A megtérés természete:** A bibliai *metanoia* nem csupán véleményváltozás, hanem a bűntől való elfordulás és Isten felé fordulás.\n"
            "* **Jézus mint Úr és Megváltó:** Krisztus személye nem osztható meg; nem lehet elfogadni a keresztjét a trónja nélkül.\n"
            "* **A gyümölcsök szükségszerűsége:** A jó cselekedetek nem *feltételei* az üdvösségnek, hanem annak elkerülhetetlen *következményei*.\n\n"
            "### PELDAK\n"
            "* **Az 1980-as évek amerikai evangéliumi válsága:** MacArthur lelkipásztori szolgálata során tömegesen találkozott olyanokkal, akik gyerekként egy nyári táborban vagy evangélizáción \"elmondtak egy imát\", majd évtizedekig nyílt bűnben és istentelenségben éltek, mégis meg voltak győződve arról, hogy \"egyszer üdvözültek, örökre üdvözültek\".\n"
            "* **A gazdag ifjú esete (Márk 10:17-22):** MacArthur kulcspéldája arra, hogy Jézus sosem adott olcsó, felszínes belépőt az örök életbe, hanem azonnal szembesítette a bűnös a bálványaival.\n\n"
            "### BIBLIA\n"
            "* **Máté 7:21-23:** Sokan mondják majd \"Uram, Uram\", de akik nem cselekszik az Atya akaratát, azokat Jézus elutasítja.\n"
            "* **Lukács 14:25-33:** A tanítványság költségének kiszámítása – Jézus nem olcsó belépőt kínált, hanem teljes önmegtagadást.\n"
            "* **Jakab 2:14-26:** A cselekedetek nélküli hit halott.\n\n"
            "### MERLEG\n"
            "#### Miben van igazsága? (Erősségek)\n"
            "* Hatékonyan leplezi le a névleges, életváltozás nélküli \"kereszténységet\".\n"
            "* Visszaállítja a bűnbánat és a Krisztus iránti engedelmesség bibliai súlyát.\n\n"
            "#### Hol lehet tévedése vagy súlypont-problémája? (Kritika)\n"
            "* **Üdvbizonyosság válsága:** Ha az üdvösség valódiságát folyamatosan az engedelmesség mértékén mérjük le, a hívő könnyen elveszítheti a kegyelembe vetett bizonyosságát, és törvénykezésbe csúszhat.\n"
            "* **Kegyelem vs. Törvény elmosódása:** Kritikusai szerint összemossa az *üdvösség* feltételeit a *tanítványság* feltételeivel.\n"
        )

        sample_2 = (
            "---\n"
            "id: hagin_hivo_hatalma\n"
            'title: "A hívő hatalma"\n'
            'author: "Kenneth E. Hagin"\n'
            'tradition: "Pünkösdi / Hit Szava (Word of Faith)"\n'
            "year: 1967\n"
            'topics: ["Szellemi hadviselés", "Hit", "Gyógyulás", "Krisztusban való identitás"]\n'
            'bible_anchors: ["Efézus 1:18-23", "Efézus 2:6", "Lukács 10:19", "Márk 11:23-24"]\n'
            "---\n\n"
            "### KIVONAT\n"
            "Hagin alaptétele, hogy a keresztények többsége nem ismeri azt a szellemi autoritást, amelyet Krisztus a feltámadása után az Egyházra ruházott. A hívő nem könyörgő koldus, hanem Krisztussal együtt a mennyei helyekre ültetett uralkodó.\n\n"
            "* **A hatalom átruházása:** Jézus legyőzte a Sátánt, és a nevében adott hatalmat átadta a gyülekezetnek (Lukács 10:19).\n"
            "* **A szavak ereje (Pozitív megvallás):** A hitet a szívben kell hinni és a szájjal kell megvallani; a negatív beszéd teret enged az ellenségnek.\n"
            "* **Betegség és elnyomás elleni fellépés:** A hívőnek nem Istent kell kérlelnie, hogy tegyen valamit az ördög ellen, hanem neki magának kell parancsolnia Jézus nevében.\n\n"
            "### PELDAK\n"
            "* **1934, 17 évesen, halálos ágyon (Texas):** Veleszületett szívbetegséggel és bénulással feküdt, öt orvos lemondott róla. A Márk 11:23-24-et olvasva jutott arra a felismerésre, hogy \"hinnie kell, hogy meggyógyult, mielőtt látná\". Kimondta hitből, és felkelt az ágyból.\n"
            "* **A démoni látomás (1952):** Hagin beszámolója szerint egy látomásban Jézus megjelent neki, miközben egy démon zajongott közöttük; Jézus nem űzte el a démont, hanem azt mondta Haginnek: *\"Te tegyél ellene valamit, én már neked adtam a hatalmat!\"*\n\n"
            "### BIBLIA\n"
            "* **Efézus 1:18-23 és 2:6:** Krisztus minden fejedelemség és hatalmasság fölé emeltetett, és minket vele együtt ültetett a mennyekbe.\n"
            "* **Lukács 10:19:** \"Íme, hatalmat adtam nektek, hogy kígyókon és skorpiókon tapodjatok...\"\n"
            "* **Márk 11:23:** Aki a hegynek mondja, hogy emelkedjék fel, és nem kételkedik a szívében, meglesz neki.\n\n"
            "### MERLEG\n"
            "#### Miben van igazsága? (Erősségek)\n"
            "* Hangsúlyozza a hívő Krisztusban való új identitását és győztes pozícióját a passzív, áldozati szemlélettel szemben.\n"
            "* Komolyan veszi a láthatatlan szellemi világ valóságát és az imádság erejét.\n\n"
            "#### Hol lehet tévedése vagy súlypont-problémája? (Kritika)\n"
            "* **Isten szuverenitásának háttérbe szorítása:** A hitet gyakran szinte mechanikus \"szellemi törvényként\" kezeli, amelyre Isten köteles reagálni, figyelmen kívül hagyva Isten szuverén akaratát (1János 5:14).\n"
            "* **A szenvedés teológiájának hiánya:** Ha a betegség vagy a próbatétel mindig csak a \"hit hiányának\" vagy a \"rossz megvallásnak\" a következménye, az súlyos lelki terhet és bűntudatot ró a szenvedő hívőkre (pl. Pál tövise, Jób könyve).\n"
        )

        with open(BOOKS_DIR / "macarthur_evangelium.md", "w", encoding="utf-8") as f:
            f.write(sample_1)
        with open(BOOKS_DIR / "hagin_hivo_hatalma.md", "w", encoding="utf-8") as f:
            f.write(sample_2)

def parse_book_file(filepath):
    """Beolvassa a Markdown fájlt, szétválasztja a YAML fejlécet és a 4 fő szekciót."""
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    parts = content.split("---", 2)
    if len(parts) < 3:
        return None

    meta = yaml.safe_load(parts[1])
    body = parts[2]

    sections = {"KIVONAT": "", "PELDAK": "", "BIBLIA": "", "MERLEG": ""}
    current_sec = None
    for line in body.splitlines():
        s_line = line.strip()
        if s_line == "### KIVONAT":
            current_sec = "KIVONAT"
        elif s_line == "### PELDAK":
            current_sec = "PELDAK"
        elif s_line == "### BIBLIA":
            current_sec = "BIBLIA"
        elif s_line == "### MERLEG":
            current_sec = "MERLEG"
        elif current_sec:
            sections[current_sec] += line + "\n"

    meta["sections"] = sections
    return meta

def load_all_books():
    books = []
    for file in BOOKS_DIR.glob("*.md"):
        parsed = parse_book_file(file)
        if parsed:
            books.append(parsed)
    return sorted(books, key=lambda x: x["author"])

def load_debates():
    with open(DEBATES_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_debate_comment(book_id, author_name, stance, comment_text):
    debates = load_debates()
    if book_id not in debates:
        debates[book_id] = []
    debates[book_id].append({
        "user": author_name,
        "stance": stance,
        "text": comment_text,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M")
    })
    with open(DEBATES_FILE, "w", encoding="utf-8") as f:
        json.dump(debates, f, ensure_ascii=False, indent=2)

# --- INICIALIZÁLÁS ---
init_storage()
books = load_all_books()

# --- OLDALSÁV (NAVIGÁCIÓ ÉS SZŰRŐK) ---
st.sidebar.title("📖 Teológiai Könyvtár")
mode = st.sidebar.radio(
    "Nézet kiválasztása:",
    ["📚 Könyvek & Vitarész", "⚖️ Szerzők Összevetése", "➕ Új könyv hozzáadása"]
)

st.sidebar.markdown("---")
all_traditions = sorted(list(set(b["tradition"] for b in books)))
selected_tradition = st.sidebar.multiselect("Szűrés irányzatra:", all_traditions, default=all_traditions)
filtered_books = [b for b in books if b["tradition"] in selected_tradition]
# --- 1. NÉZET: KÖNYVEK & VITARÉSZ ---
if mode == "📚 Könyvek & Vitarész":
    st.title("Keresztény Könyvkivonatok és Teológiai Mérleg")

    if not filtered_books:
        st.warning("Nincs a szűrésnek megfelelő könyv.")
    else:
        book_titles = {f"{b['author']}: {b['title']}": b for b in filtered_books}
        selected_label = st.selectbox("Válassz egy művet a részletes elemzéshez:", list(book_titles.keys()))
        book = book_titles[selected_label]

        col1, col2, col3 = st.columns([2, 2, 1])
        col1.markdown(f"**Szerző:** {book['author']}")
        col2.markdown(f"**Teológiai irányzat:** {book['tradition']}")
        col3.markdown(f"**Megjelenés:** {book.get('year', 'N/A')}")

        st.markdown("**Fő témakörök:** " + ", ".join([f"`{t}`" for t in book.get("topics", [])]))
        st.markdown("**Kulcs igeszakaszok:** " + ", ".join([f"*{v}*" for v in book.get("bible_anchors", [])]))
        st.markdown("---")

        tab1, tab2, tab3, tab4, tab5 = st.tabs([
            "📝 Mélykivonat",
            "💡 Alapító Példák & Tapasztalatok",
            "✝️ Bibliai alapozás",
            "⚖️ Teológiai Mérleg (Súlypontok)",
            "💬 Vitarész & Hozzászólások"
        ])

        with tab1:
            st.markdown(book["sections"]["KIVONAT"])

        with tab2:
            peldak = book["sections"].get("PELDAK", "").strip()
            if peldak:
                st.info("Az alábbi személyes élmények, életrajzi fordulópontok vagy híres példázatok adják a könyv kiindulópontját:")
                st.markdown(peldak)
            else:
                st.caption("Ehhez a könyvhöz még nem rögzítettünk külön alapító példát vagy élettapasztalatot.")

        with tab3:
            st.markdown(book["sections"]["BIBLIA"])

        with tab4:
            st.markdown(book["sections"]["MERLEG"])

        with tab5:
            st.subheader(f"Vita és reflexiók: {book['title']}")
            st.info("Itt megoszthatod, miben látsz bibliai igazságot a szerző tanításában, és hol érzel tévedést vagy aránytévesztést.")

            with st.form("debate_form", clear_on_submit=True):
                c1, c2 = st.columns([1, 2])
                user_name = c1.text_input("Neved / Beceneved:", placeholder="pl. Péter")
                stance = c2.selectbox("Álláspont típusa:", [
                    "🟢 Megerősítés (Bibliai igazság)",
                    "🟡 Súlyponti kritika (Aránytévesztés)",
                    "🔴 Teológiai ellenvetés (Tévedés)",
                    "🔵 Kérdés / Kiegészítés"
                ])
                comment = st.text_area("Érvelésed (érdemes igehelyekkel alátámasztani):", height=120)
                submitted = st.form_submit_button("Hozzászólás rögzítése")

                if submitted and user_name and comment:
                    save_debate_comment(book["id"], user_name, stance, comment)
                    st.success("Hozzászólás elmentve!")
                    st.rerun()

            debates = load_debates().get(book["id"], [])
            if not debates:
                st.caption("Még nem érkezett hozzászólás ehhez a könyvhöz. Légy te az első!")
            else:
                for d in reversed(debates):
                    with st.container(border=True):
                        st.markdown(f"**{d['user']}** • `{d['stance']}` • *{d['timestamp']}*")
                        st.write(d["text"])

# --- 2. NÉZET: SZERZŐK ÖSSZEVETÉSE ---
elif mode == "⚖️ Szerzők Összevetése":
    st.title("Szerzők és Teológiai Súlypontok Összevetése")
    st.write("Válassz ki két könyvet, hogy egymás mellett lásd a kivonatukat, a példáikat, a bibliai érveiket és a kritikai mérlegüket.")

    if len(books) < 2:
        st.warning("Az összevetéshez legalább két könyvre van szükség az adatbázisban.")
    else:
        book_map = {f"{b['author']} – {b['title']}": b for b in books}
        options = list(book_map.keys())

        col_sel1, col_sel2 = st.columns(2)
        left_choice = col_sel1.selectbox("1. Szerző / Könyv:", options, index=0)
        right_choice = col_sel2.selectbox("2. Szerző / Könyv:", options, index=min(1, len(options)-1))

        compare_section = st.radio(
            "Mit szeretnél összehasonlítani?",
            [
                "⚖️ Teológiai Mérleg (Erősségek és Kritika)",
                "📝 Mélykivonat",
                "💡 Alapító Példák & Tapasztalatok",
                "✝️ Bibliai alapozás"
            ],
            horizontal=True
        )

        if "Mérleg" in compare_section:
            sec_key = "MERLEG"
        elif "Mélykivonat" in compare_section:
            sec_key = "KIVONAT"
        elif "Példák" in compare_section:
            sec_key = "PELDAK"
        else:
            sec_key = "BIBLIA"

        left_book = book_map[left_choice]
        right_book = book_map[right_choice]

        st.markdown("---")
        c_left, c_right = st.columns(2)

        with c_left:
            st.subheader(left_book["author"])
            st.caption(f"*{left_book['title']}* ({left_book['tradition']})")
            content_l = left_book["sections"].get(sec_key, "").strip()
            st.markdown(content_l if content_l else "*Nincs rögzített adat ebben a szekcióban.*")

        with c_right:
            st.subheader(right_book["author"])
            st.caption(f"*{right_book['title']}* ({right_book['tradition']})")
            content_r = right_book["sections"].get(sec_key, "").strip()
            st.markdown(content_r if content_r else "*Nincs rögzített adat ebben a szekcióban.*")

# --- 3. NÉZET: ÚJ KÖNYV HOZZÁADÁSA FELÜLETRŐL ---
elif mode == "➕ Új könyv hozzáadása":
    st.title("Új könyvkivonat létrehozása")
    st.write("Itt közvetlenül létrehozhatsz egy új `.md` fájlt a `data/books/` mappában, amelyet aztán GitHubra is feltölthetsz.")

    with st.form("new_book_form"):
        c1, c2 = st.columns(2)
        file_id = c1.text_input("Fájl azonosító (ékezet nélkül, pl. keller_tekozlo_isten):")
        author = c2.text_input("Szerző neve (pl. Tim Keller):")

        c3, c4, c5 = st.columns([2, 2, 1])
        title = c3.text_input("Könyv címe:")
        tradition = c4.text_input("Teológiai irányzat (pl. Református / Presbiteriánus):")
        year = c5.number_input("Megjelenés éve:", min_value=100, max_value=2030, value=2000)

        topics_str = st.text_input("Témakörök (vesszővel elválasztva):", placeholder="Kegyelem, Vallásosság, Megtérés")
        bible_str = st.text_input("Kulcs igehelyek (vesszővel elválasztva):", placeholder="Lukács 15:11-32, Róma 3:21-26")

        kivonat_txt = st.text_area("1. Mélykivonat (Markdown formázás használható):", height=200)
        peldak_txt = st.text_area("2. Alapító Példák & Élettapasztalatok (mire alapozza a szerző a könyvet):", height=130)
        biblia_txt = st.text_area("3. Bibliai alapozás és exegézis:", height=150)
        merleg_txt = st.text_area(
            "4. Teológiai Mérleg (Erősségek és Kritikai pontok):",
            height=180,
            value="#### Miben van igazsága? (Erősségek)\n* \n\n#### Hol lehet tévedése vagy súlypont-problémája? (Kritika)\n* "
        )

        save_btn = st.form_submit_button("Könyv mentése a könyvtárba")

        if save_btn:
            if not file_id or not author or not title:
                st.error("A fájl azonosító, a szerző és a cím megadása kötelező!")
            else:
                clean_id = re.sub(r'[^a-zA-Z0-9_]', '', file_id.lower())
                topics_list = [t.strip() for t in topics_str.split(",") if t.strip()]
                bible_list = [b.strip() for b in bible_str.split(",") if b.strip()]

                md_lines = [
                    "---",
                    f"id: {clean_id}",
                    f'title: "{title}"',
                    f'author: "{author}"',
                    f'tradition: "{tradition}"',
                    f"year: {int(year)}",
                    f"topics: {json.dumps(topics_list, ensure_ascii=False)}",
                    f"bible_anchors: {json.dumps(bible_list, ensure_ascii=False)}",
                    "---",
                    "",
                    "### KIVONAT",
                    kivonat_txt,
                    "",
                    "### PELDAK",
                    peldak_txt,
                    "",
                    "### BIBLIA",
                    biblia_txt,
                    "",
                    "### MERLEG",
                    merleg_txt,
                    ""
                ]
                md_content = "\n".join(md_lines)

                target_path = BOOKS_DIR / f"{clean_id}.md"
                with open(target_path, "w", encoding="utf-8") as f:
                    f.write(md_content)
                st.success(f"Sikeresen elmentve: `{target_path}`! Most már kiválaszthatod a Könyvek menüben.")
