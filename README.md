# LeanType Dictionaries

Official autocorrect and next-word dictionaries for [LeanType Keyboard](https://github.com/LeanBitLab/LeanType), built from openly licensed word lists and web text.

## 📋 System Requirements

- **Host Keyboard**: [LeanType](https://github.com/LeanBitLab/LeanType). In-app download and zip import need LeanType 4.4.3 beta 1 or newer.

---

## 📥 Getting a Dictionary

The [latest release](https://github.com/LeanBitLab/LeanType-Dictionaries/releases/latest) has a table with the current links for every language, including languages it did not change.

Download **one zip** per language. Each holds the dictionary (words, autocorrect, spell checking) and next-word suggestions.

| zip | next-word suggestions |
|---|---|
| lite | about 3.5 MB |
| full | about 6 MB, more of them |

- **Standard flavor**: **Settings → Languages & Layouts → Dictionaries**, pick the language and tap **Download** under *LeanType*.
- **Offline flavor**: download the zip from the release and import it on the same screen.
- **Older LeanType versions**: unzip and import `main.dict` alone (no next-word suggestions).

LeanType, HeliBoard and your own imported dictionary can be installed side by side; pick the one to use on that screen.

Languages marked *(beta)* met most but not all of our quality checks.

---

## 🌍 Languages

<!-- languages:start -->
32 ready, 5 beta, 5 not released yet.

| language | status | version | words | coverage |
|---|---|---|---|---|
| Afrikaans | ✅ ready | v1 | 215,276 | 98.1% |
| Arabic | ⏳ not released yet | - | - | 88.6% |
| Bangla | 🧪 beta | v1 | 147,920 | 93.5% |
| Bulgarian | ✅ ready | v1 | 898,095 | 98.8% |
| Catalan | ✅ ready | v1 | 238,973 | 98.6% |
| Cebuano | ⏳ not released yet | - | - | 83.7% |
| Czech | ✅ ready | v1 | 3,154,966 | 99.5% |
| Danish | ✅ ready | v1 | 1,383,572 | 99.5% |
| Dutch | ✅ ready | v1 | 529,765 | 99.4% |
| English | ✅ ready | v1 | 280,155 | 99.8% |
| English (UK) | ⏳ not released yet | - | - | 99.6% |
| Esperanto | ✅ ready | v1 | 249,832 | 97.9% |
| Estonian | 🧪 beta | v1 | 724,290 | 94.0% |
| Finnish | 🧪 beta | v1 | 322,934 | 93.6% |
| French | ✅ ready | v1 | 670,973 | 99.7% |
| Galician | ✅ ready | v1 | 171,045 | 98.2% |
| German | ✅ ready | v1 | 1,343,006 | 99.1% |
| Hebrew | ✅ ready | v1 | 193,909 | 97.3% |
| Hindi | ✅ ready | v1 | 68,519 | 98.1% |
| Hungarian | ✅ ready | v1 | 1,058,127 | 97.8% |
| Icelandic | ✅ ready | v1 | 289,228 | 97.8% |
| Indonesian | ✅ ready | v1 | 229,430 | 95.2% |
| Irish | ✅ ready | v1 | 842,763 | 98.9% |
| Italian | ✅ ready | v1 | 202,606 | 97.8% |
| Kazakh | ⏳ not released yet | - | - | 86.7% |
| Latvian | ✅ ready | v1 | 346,832 | 98.4% |
| Lithuanian | ✅ ready | v1 | 442,632 | 98.2% |
| Malagasy | 🧪 beta | v1 | 14,485 | 91.3% |
| Nepali | 🧪 beta | v1 | 597,225 | 90.0% |
| Persian | ✅ ready | v1 | 1,520,799 | 96.5% |
| Polish | ✅ ready | v1 | 2,599,598 | 99.6% |
| Portuguese | ✅ ready | v1 | 1,182,526 | 99.2% |
| Portuguese (Brazil) | ⏳ not released yet | - | - | 99.6% |
| Romanian | ✅ ready | v1 | 2,438,595 | 99.5% |
| Russian | ✅ ready | v1 | 1,541,966 | 99.5% |
| Slovak | ✅ ready | v1 | 741,971 | 98.8% |
| Slovenian | ✅ ready | v1 | 1,184,390 | 98.3% |
| Spanish | ✅ ready | v1 | 698,725 | 97.9% |
| Swedish | ✅ ready | v1 | 1,129,239 | 99.5% |
| Turkish | ✅ ready | v1 | 1,393,801 | 95.1% |
| Ukrainian | ✅ ready | v1 | 1,347,676 | 98.0% |
| Vietnamese | ✅ ready | v1 | 11,748 | 98.1% |
<!-- languages:end -->

**Coverage** is the share of words in a sample of everyday sentences (from Tatoeba) that the word list knows. A language is held back until it meets the quality bar.

---

## ✏️ Adding or Removing Words

Send a pull request that adds the word to `additions/<language>.txt` or `removals/<language>.txt` (see the README in each folder). Language codes are in `languages.tsv`.

---

## 🛠️ Maintainer Guide: Building Dictionaries

### Automated Build Workflow

1. Run **Build dictionaries** from the **Actions** tab with language codes (or `all`).
2. It builds English first, then the other languages, checks each against the quality bar and makes a **draft** release. Only the languages you built are uploaded.
3. Publish the draft. `manifest.json`, which the app reads, is then updated automatically.

Never delete an old release: newer release notes and the manifest link into it.

### Local Build

Needs Linux, Python 3.11+, g++, make, Java 17+, `curl`, `hunspell`, about 4 GB of free memory and 10 GB of disk, and a LeanType checkout (`JNI=<checkout>/app/src/main/jni`) for the scoring tool.

```bash
python3 pipeline/run_langs.py mybatch en:eng            # English first: other lists are compared with it
python3 pipeline/run_langs.py mybatch pl:pol it:ita     # language:tatoeba-code
python3 pipeline/run_langs.py mybatch sk:slk:gaps-sk    # third part: the list setting from languages.tsv
```

Downloaded data goes to `~/ldict-data` (`LDICT_DATA` changes it), outputs to `arms/`.

---

## 📜 License

Scripts are licensed under the [GNU General Public License v3.0](LICENSE) (GPL-3.0), matching LeanType. Dictionary files follow the terms of their sources, listed per language in `LICENSES/`.

## 💖 Support the Development

If you find this project helpful, consider supporting the continuous development of the LeanType ecosystem:

<div align="left">
  <a href="https://github.com/sponsors/LeanBitLab" target="_blank">
    <img src="https://img.shields.io/badge/Sponsor-GitHub%20Sponsors-EA4AAA?style=for-the-badge&logo=githubsponsors&logoColor=white" alt="GitHub Sponsors" />
  </a>
  <a href="https://opencollective.com/leanbitlab-org" target="_blank">
    <img src="https://img.shields.io/badge/Donate-Open%20Collective-7B93FE?style=for-the-badge&logo=opencollective&logoColor=white" alt="Open Collective" />
  </a>
</div>
