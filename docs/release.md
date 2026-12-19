# Making a release

This page is the checklist for publishing a version of ARCOPY on GitHub with a DOI from Zenodo. The release files
are at the top of the repository, next to `README.md`: [`CITATION.cff`](../CITATION.cff), [`.zenodo.json`](../.zenodo.json) and
[`CHANGELOG.md`](../CHANGELOG.md). GitHub and Zenodo read them only there. In this repository the program folder is the
top of the repository: `main.py`, `README.md` and `Start ARCOPY Studio.bat` are at the top, and the folders `checks/`,
`web/` and `tools/` of the development copy are not in it.

ARCOPY has one public repository, the one of the earlier versions
(`ARtIStE-Research-Group/ARCOPY-Studio`, renamed from `OpenseesPy-concrete-2D-frame-optimizer-` for version 2.0.0; branch `main`, tags `v1.2.0` and `v1.3.0`). Version
2.0.0 is published **in that repository**, as a new commit, a new tag and a new GitHub release, so that its history,
its releases and its Zenodo record stay together. No new repository is made.

## What only the authors can decide

Only the authors can decide these. The files already hold the values given on 16 December 2026.

| Item | Where | Note |
|---|---|---|
| Given names, ORCIDs and affiliations of the authors | `CITATION.cff`, `.zenodo.json` (`creators`) | Filled in (16 December 2026): Gabriele Bertagnoli and Laura Sardone, Politecnico di Torino, ORCIDs given by the authors; Arman Hajiha, Giuseppe Carlo Marano and Gaurav Datta from the Zenodo record and the authors. G. Datta has no affiliation (the Zenodo record gives none): add it if wanted. |
| The authors of the citation | README, `CITATION.cff`, `.zenodo.json` | The files cite five authors (A. Hajiha, G. C. Marano, G. Bertagnoli, L. Sardone, G. Datta); the Zenodo record of ARCOPY 1.2.0 lists three (G. C. Marano, A. Hajiha, G. Datta) and the creators of the record of 1.3.0 were not checked. Decide who is an author of ARCOPY 2.0.0. |
| The GitHub address | `CITATION.cff` (`repository-code`, `url`), `CHANGELOG.md` (links at the end) | They hold the address of the repository after the rename, `https://github.com/ARtIStE-Research-Group/ARCOPY-Studio` (renamed from `OpenseesPy-concrete-2D-frame-optimizer-` for version 2.0.0; GitHub redirects the old address). The `$id` of `frame_app/framekit/project_schema.json` (and the copy of the schema inside `ARCOPY Studio.html`) is only an identifier of the schema, it does not have to open a page, and it can stay as it is. |
| The DOIs | README, `CITATION.cff` (`doi`), `.zenodo.json` (`related_identifiers`) | Set on 16 December 2026: see [The DOIs of ARCOPY on Zenodo](#the-dois-of-arcopy-on-zenodo). Release 2.0.0 as a new version of the record that has 1.3.0. |
| The SAP2000 model files of 1.3.0 | `verification/sap2000/*.sdb` (15 files, 17 MB) | They were published with version 1.3.0 and are in the history of the repository, so removing them now would not take them back. They were searched for licence data and none was found. Decide whether to keep them (see [SAP2000](#sap2000)). |
| The version number | 6 places, see step 1 | This release is 2.0.0. |
| Related works | `.zenodo.json` (`related_identifiers`) | When the paper on ARCOPY has a DOI, add it, for example `{"identifier": "10.xxxx/xxxxx", "relation": "isDescribedBy", "resource_type": "publication-article"}`. |
| Licence questions | — | See [Licences](#licences). |

## The checklist

1. **Choose the version number** and write it in these places (check AE of the development copy verifies that they agree):
   - `frame_app/framekit/__init__.py`: `__version__ = "2.0.0"`;
   - `requirements.txt`: the first line, `# ARCOPY v2.0.0`;
   - `docker-compose.yml`: `image: arcopy-studio:2.0.0`;
   - `CITATION.cff`: `version` and `date-released` (the day of the release, `YYYY-MM-DD`);
   - `.zenodo.json`: `version`;
   - `CHANGELOG.md`: move the lines of `[Unreleased]` into the section of the version, with its date.

   The program said 1.3.0 while ARCOPY Studio was being made; this release is 2.0.0 (the Zenodo record has the
   earlier console versions 1.2.0 and 1.3.0). A package called 1.4.0 was prepared but never published, so there is no
   release 1.4.0; its changes are part of 2.0.0. The engine **did** change between 1.3.0 and 2.0.0 (the questions of the
   console, the load combinations of the code, optional load groups, point loads at a position, live loads as pattern loading, the roof snow, the checks of walls): see the
   [CHANGELOG](../CHANGELOG.md). The comparison of `examples/F4-4B` with SAP2000 was made with the engine of 2.0.0; the one
   of `verification/sap2000` with the engine of 1.3.0.
2. **Make the generated files again**, if their sources changed (in the development copy, which has `tools/` and `web/`):
   - `python tools/make_project_reference.py` (the reference of the project file, from the schema). The loads part of
     `docs/project-file-reference.md` of this release (the `position` of a point load, `load_groups.automatic`, SNOW) was
     written by hand from the schema; the next run of the tool gives the same text from the schema;
   - `python web/build.py` (the page `ARCOPY Studio.html`, from `web/`). The page of this release was edited
     directly (the second example, the fonts and js-yaml inside, and the load features of
     17 December 2026: the point load with its position, the Range Add Q and the roof snow, together with the new
     `ARCOPY_SCHEMA`): make the same changes in `web/` before building the page again, or the next build will undo them.
3. **Run all the checks** (development copy): `python checks/run_all.py`. The last line must be `ALL CHECKS PASS`.
   The page starts on an empty project, as the checks AL, AB and AK assume, but it now opens on All steps (the ring) and not on
   the step Design data: a check that reads or types in a step has to click that step first. The checks that need the example
   set `arcopy.start` to `example` in the browser storage.
4. **Put the release files into the repository, commit and tag.** Clone the existing repository, copy the release folder over it (`/E` copies everything and deletes nothing, and the release folder has every file of the old repository), and look at what changed before you commit:

   ```
   git clone https://github.com/ARtIStE-Research-Group/ARCOPY-Studio.git arcopy-repo
   robocopy "ARCOPY-Studio-2.0.0" "arcopy-repo" /E /XD .git
   cd arcopy-repo
   git status
   git add -A
   git commit -m "ARCOPY 2.0.0: ARCOPY Studio, project files, batch mode, F4-4B comparison with SAP2000"
   git tag -a v2.0.0 -m "ARCOPY 2.0.0"
   ```

   `robocopy` returns codes 0 to 7 when it worked; only 8 or more means an error.
5. **Push the branch and the tag.** The repository is public and the branch is `main`. The first push asks you to sign in to GitHub:

   ```
   git push origin main
   git push origin v2.0.0
   ```
6. **Check that Zenodo is still linked to the repository**, **before** you publish the release: log in to Zenodo with
   your GitHub account, open the profile menu > GitHub, press **Sync now**, and see that the repository is switched on
   ([Zenodo: enable a repository][zen-enable]). The releases of v1.2.0 and v1.3.0 were probably archived this way, but I could not
   see it from here. Zenodo archives the releases published after this. If the switch is off, switch it on now.
7. **Publish the release on GitHub**: Releases > Draft a new release, choose the tag `v2.0.0`, title "ARCOPY v2.0.0", write the notes
   (copy the section of `CHANGELOG.md`), and press **Publish release**. Zenodo then archives the tag and gives it a
   DOI; this can take some time ([Zenodo: archive a release][zen-archive]).
8. **Check the record on Zenodo**: the title, the authors, the version and the description come from
   `.zenodo.json`; the files are the zip of the tag. Note the two DOIs (next section). If the release failed, the
   GitHub page of Zenodo shows the error, often in the metadata: correct `.zenodo.json` and release again.
9. **Check the DOI and add the badge**: open `https://doi.org/<concept DOI>` and see that it leads to the record. On
   the record page, the DOI badge gives the Markdown of the badge; put it at the top of `README.md`, with the concept DOI.
10. **Update the citation files**: the DOI of all versions is already in the README (section Citation) and in
    `CITATION.cff` (`doi`); change it only if the release made a new record. Write the DOI of 2.0.0 in the README
    (the list of versions) and in the paper. Commit. These changes go out with the next release; the GitHub page
    shows the new citation at once.
11. **For the next versions**: steps 1 to 4, push the branch and the tag, then step 7. Each new GitHub release
    gets a new version DOI under the same concept DOI. The citation files keep the concept DOI; change only
    `version` and `date-released`.

## Concept DOI and version DOIs

Zenodo gives a record two kinds of DOI ([Zenodo: DOI versioning][zen-versioning]):

- the **concept DOI** stands for all the versions of ARCOPY. It always leads to the latest version. It does not
  change from one release to the next;
- each version gets its own **version DOI**. It leads to that version only. Every new GitHub release creates a new
  version, with a new version DOI ([GitHub Docs][gh-cite]).

On the record page, the box Versions shows the concept DOI ("Cite all versions"). Use:

- the **concept DOI** in the README, in `CITATION.cff` and in the badge, to cite ARCOPY in general;
- the **version DOI** of the version you used, in a paper whose results must be reproducible. Zenodo recommends the
  version DOI for this, and its citation box gives it by default ([Zenodo: DOI versioning][zen-versioning]).

Only new files make a new version: changing the metadata of a record (title, description…) keeps its DOI
([Zenodo: DOI versioning][zen-versioning]).

### The DOIs of ARCOPY on Zenodo

`10.5281/zenodo.22812753` is the DOI of all versions of the ARCOPY record on Zenodo (the concept DOI). It always
resolves to the latest version, and it is the DOI in the README and in `CITATION.cff`. The record is "ARCOPY: Seismic
Assessment and cost-based retrofit Optimization of RC frames with OpenSeesPy" (software, MIT).

| Version | DOI | Source |
|---|---|---|
| 1.2.0 | 10.5281/zenodo.23686655 | Read on the Zenodo record on 16 December 2026: published 27 October 2026, creators G. C. Marano, A. Hajiha and G. Datta. |
| 1.3.0 | 10.5281/zenodo.24494048 | Given by the authors on 16 December 2026 as the latest version on Zenodo. I could not open this record (the fetch service was limited that day), so its creators and files are not checked here. |
| 2.0.0 | 10.5281/zenodo.25419768 | This release. Published on Zenodo on 19 December 2026, by hand, as a new version of the record of 1.3.0. |

`.zenodo.json` says that this release is a new version of 1.3.0 (`related_identifiers`, `isNewVersionOf`,
10.5281/zenodo.24494048). Zenodo keeps the list of versions of a record by itself, so if Zenodo rejects this line,
remove it.

To keep the DOI of all versions, release 2.0.0 as a new version of this record:

- **Through the GitHub link (steps 4 to 9 above):** this is the way if the existing repository is the one linked to this
  record, which is probable because 1.2.0 and 1.3.0 have GitHub releases. Look at the GitHub page of Zenodo before
  the release, and check after it that the new version is under the same record (the concept DOI is the same).
- **By hand, if the link is off:** on the record press **New version**, upload the zip of this release
  (`ARCOPY-Studio-2.0.0.zip`), change the version (2.0.0), the authors and the description, and publish.

A DOI cannot be reserved in advance for a release made through the GitHub link; it can be reserved only for an upload
made by hand ([Zenodo FAQ: pre-reserve a DOI][zen-reserve]). The version DOI of 2.0.0 is therefore known only when
Zenodo publishes it. After that, use it in the paper on ARCOPY Studio for the version that was tested, and keep the
DOI of all versions in the README.

## The metadata files

- **`.zenodo.json`** describes the record for Zenodo: title, creators, version, description, licence, keywords.
  When a repository has both `.zenodo.json` and `CITATION.cff`, Zenodo uses only `.zenodo.json`
  ([Zenodo: .zenodo.json][zen-json], [Zenodo FAQ: CITATION.cff][zen-cff]).
- **`CITATION.cff`** is read by GitHub for the "Cite this repository" box ([Zenodo: CITATION.cff][zen-cff-doc]).
- Keep the two files in agreement on the title, the version and the authors: check AE compares them.

## Licences

### ARCOPY

ARCOPY is released under the MIT licence ([`LICENSE`](../LICENSE)), copyright 2026 Giuseppe Carlo Marano and
Arman Hajiha (ARTISTE Research Group, Politecnico di Torino).

### The Python packages

ARCOPY does not include its packages: pip installs them on the user's computer, each with its own licence. The
licences below were read from the installed packages (`requirements.txt`, December 2026).

| Package | Licence | With MIT |
|---|---|---|
| NumPy | BSD-3-Clause (with parts under 0BSD, MIT, Zlib, CC0-1.0) | compatible |
| pandas | BSD-3-Clause | compatible |
| Matplotlib | Matplotlib licence (based on the PSF licence) | compatible |
| Pillow | MIT-CMU | compatible |
| openpyxl | MIT | compatible |
| PyYAML | MIT | compatible |
| XlsxWriter | BSD-2-Clause | compatible |
| python-docx | MIT | compatible |
| Optuna | MIT | compatible |
| FastAPI | MIT | compatible |
| Uvicorn | BSD-3-Clause | compatible |
| OpenSeesPy | OpenSeesPy licence (below) | not open source: see below |

The web page contains js-yaml 4.1.0 (MIT licence), which reads YAML files, and the fonts IBM Plex Sans and IBM Plex
Mono (SIL Open Font License 1.1), inside the file, so that it needs no internet. Their notices and licence texts are in
[`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md).

### OpenSees and OpenSeesPy

ARCOPY cannot run without OpenSeesPy, and OpenSeesPy is not under a free licence:

- **OpenSees** is copyright of the Regents of the University of California. Educational, research and non-profit
  entities may use, copy, modify and distribute it for non-commercial purposes; other entities may use it for
  internal purposes; putting it into commercial products needs permission from the University of California
  ([OpenSees copyright][os-copyright]).
- **OpenSeesPy** (the `LICENSE.md` of the `openseespy` package): "free for research, education, and internal use".
  Commercial redistribution, "such as, but not limited to, an application or cloud-based service that uses import
  openseespy", needs a licence from the OpenSeesPy author.

The README says: "OpenSees / OpenSeesPy are free for education, research and non-profit use." This is the short
form; the terms above are the full ones.

### SAP2000

Two comparisons use SAP2000 v24.2.0, a commercial program of Computers and Structures, Inc. (SAP2000 is a registered
trademark of that company). SAP2000 is not part of ARCOPY. The programs of the comparisons build the model through its
programming interface and need a licence to run.

- `examples/F4-4B/` (version 2.0.0): only the numbers that the authors' own licensed copy exported as CSV tables, and the
  build log, are published. SAP2000 model and work files (`.sdb`, `.$2k`, `.OUT`, `.LOG`, `.Y*`, `.K*`, `.msh` and the
  others) can hold licence data and are not published: `.gitignore` keeps them out of the folder
  `examples/F4-4B/f44_results/`, where only `*.csv` and `build_log.txt` are allowed. The tables were searched for the
  words licence, serial, registered, activation and for the name of the computer: none is in them.
- `verification/sap2000/` (version 1.3.0, already public): it holds 15 SAP2000 model files (`.sdb`, 17 MB), the
  result tables and the scripts. A search of the text strings of all 15 files for the words licence, serial,
  registered, activation, owner, company and user, and for the names of the computer and of the user, found nothing. The files are in the
  history of the repository; removing them from the folder would not take them back from the history (that would need
  a rewrite of the history, which this release does not do). `.gitignore` stops new SAP2000 work files from being added.

### Decisions for the authors

1. **MIT and OpenSeesPy.** The MIT licence lets anyone use ARCOPY's own code, also commercially; but whoever runs
   ARCOPY also uses OpenSeesPy and must respect its terms. Keeping MIT is possible; the README and this page say
   so. Decide whether this is what you want.
2. **An online service or a Docker image.** A server of ARCOPY reachable by other people is "a cloud-based service
   that uses import openseespy". For research and education this fits OpenSeesPy's terms; a commercial service needs
   a licence. A Docker image that contains OpenSeesPy redistributes it. Decide before publishing either (see
   [Deployment](deployment.md)).
3. **Copyright holders.** `LICENSE` names G. C. Marano and A. Hajiha; the citation has five authors. Decide whether
   other authors who wrote code are copyright holders, and check the rules of Politecnico di Torino on software made
   by its staff and PhD students.
4. **Logos.** `frame_app/images/` and `web/assets/` hold the logos of Politecnico di Torino, ArtIStE and ARCOPY;
   they are in the reports and in the page. The MIT licence covers code, not logos: check that the logo of
   Politecnico di Torino may be published in a public repository.
5. **The SAP2000 results and models.** The CSV tables are numbers exported by a licensed copy of SAP2000, and
   `verification/sap2000` holds the `.sdb` models of version 1.3.0. This release contains no SAP2000 program, and the
   licence agreement of your SAP2000 was not read for it: check that it allows you to publish these results, the comparison
   and the model files, as most papers do. Then decide whether the 15 `.sdb` files stay in the repository (they are needed only to open the
   models in SAP2000; the scripts rebuild them) or are removed from the tree of 2.0.0.
6. **The name of the group** is written in three ways: ARTISTE (`LICENSE`), ArtIStE (README) and ArtISte
   (`$id` of the schema). Choose one.

[gh-cite]: https://docs.github.com/en/repositories/archiving-a-github-repository/referencing-and-citing-content
[zen-enable]: https://help.zenodo.org/docs/github/enable-repository
[zen-archive]: https://help.zenodo.org/docs/github/archive-software/github-upload
[zen-versioning]: https://zenodo.org/help/versioning
[zen-reserve]: https://support.zenodo.org/help/en-gb/24-github-integration/73-can-i-pre-reserved-a-doi-before-a-github-release
[zen-json]: https://help.zenodo.org/docs/github/describe-software/zenodo-json
[zen-cff]: https://support.zenodo.org/help/en-gb/24-github-integration/96-how-does-a-citation-cff-file-affect-metadata-of-my-github-release
[zen-cff-doc]: https://help.zenodo.org/docs/github/describe-software/citation-file/
[os-copyright]: https://opensees.berkeley.edu/OpenSees/copyright.php

<!-- Zenodo's behaviour above was checked on 6 December 2026 on the pages linked. -->
