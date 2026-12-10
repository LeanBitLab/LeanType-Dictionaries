# LeanType Dictionaries

Official autocorrect and next-word dictionaries for [LeanType Keyboard](https://github.com/LeanBitLab/LeanType), built from openly licensed word lists and web text.

## 📋 System Requirements

- **Host Keyboard**: [LeanType](https://github.com/LeanBitLab/LeanType). In-app download and zip import need a LeanType version that is not released yet.

---

## 📥 Getting a Dictionary

The [latest release](https://github.com/LeanBitLab/LeanType-Dictionaries/releases/latest) has a table with the current links for every language, including languages it did not change.

Download **one zip** per language. Each holds the dictionary (words, autocorrect, spell checking) and next-word suggestions.

| zip | next-word suggestions |
|---|---|
| lite | about 3.5 MB |
| full | about 6 MB, more of them |

- **Standard flavor**: **Settings → Languages & Layouts → Dictionaries**, pick the language and download.
- **Offline flavor**: download the zip from the release and import it on the same screen.
- **Before LeanType can open the zips**: unzip and import `main.dict` alone (no next-word suggestions).

Languages marked *(beta)* met most but not all of our quality checks.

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
