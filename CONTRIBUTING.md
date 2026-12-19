# Contributing to ARCOPY

## Report a problem or ask a question

Open an issue on GitHub (the **Issues** tab of this repository). Please write:

- the ARCOPY version (the line under the title of `README.md`, or `arcopy_version` at `http://127.0.0.1:8765/api/health`
  when the server is running);
- the operating system and the Python version (`python --version`);
- what you did, what you expected and what happened, with the message of the console or the `build_log.txt` of the run;
- the project file (`.json`), if it can be shared.

Do not attach SAP2000 model files or anything with licence data. See [`docs/troubleshooting.md`](docs/troubleshooting.md)
for the problems that are already known.

## Propose a change

1. Fork the repository and make a branch.
2. Make the change and describe it in the pull request: what it changes and why.
3. A change to the engine (`frame_app/framekit/`) must keep the results of the example `examples/F4-4B/F4-4B.json`:
   run it as in [`examples/F4-4B/README.md`](examples/F4-4B/README.md) and say in the pull request whether the numbers
   changed.
4. Add a line to [`CHANGELOG.md`](CHANGELOG.md) under `[Unreleased]`.

## Licence

ARCOPY is under the [MIT licence](LICENSE). A contribution is accepted under the same licence. Third-party parts that
come with the web page are listed in [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).

## SAP2000

SAP2000 is not part of ARCOPY. Only CSV tables exported by a licensed copy are in `examples/F4-4B/f44_results/`;
`.gitignore` keeps the model and work files of SAP2000 out of the repository. Do not add them.
