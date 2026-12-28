# Notebook overflow pattern

Notebooks here are **manual, on-demand Colab routes**, not part of the MCP
server or Research Desk. They exist for the case where a job will not fit the
16 GB laptop GPU and an A100/H100-class session is needed. For scripted
headless ADC runs (`colab --auth adc`, `COLAB_CLI_PUBLIC_API=0`), use the
opt-in local CLI wrapper `tools/colab_dispatch.py` instead of pasting commands
by hand; it remains strictly manual and is never exposed through
`tools/regen_mcp.py` or Research Desk.
Read [../docs/COMPUTE_PROVIDERS.md](../docs/COMPUTE_PROVIDERS.md) first.

## Rules

1. Open the notebook in Colab yourself, pick a GPU runtime, and run it. Nothing
   starts it for you.
2. The Colab kernel is local to Colab. It does not see this repo, `data/`,
   `.env`, or host credentials. Upload/clone inputs explicitly.
3. Pin versions, repository commits, and model-parameter URLs inside the
   notebook. Record them with the output; "latest" is not reproducible.
4. Export structures, manifests, and SHA-256 hashes before the kernel dies.
   Kernel-local storage is lost on recycle.
5. Keep outputs under ignored `data/structures/<model>/<run>/` when you copy
   them back. Never commit a notebook output that contains a key.

## Example

`openfold3-colab.ipynb` is a minimal 1UBQ smoke fold. It:

- refuses to run without a visible GPU;
- pip-installs `openfold3==0.5.1` (`>=0.5.0`, matching the OpenBind-0 checkpoint)
  and downloads the pinned `of3-ob-2025-06-30-174k.pt` parameters over HTTPS
  with verified byte-size (`2,287,872,989` B) and SHA-256 checks before loading
  pickle-backed weights;
- runs one diffusion sample with the MSA server disabled;
- writes a `structure_compare.py`-compatible list-shaped `manifest.json`
  (`files` array) alongside the outputs, zips the archive, and prints its
  SHA-256 for download.

It is deliberately not a campaign runner. Free T4 sessions may OOM; OpenFold3
upstream lists 32 GB memory and tests on 40 GB A100s. For protein-ligand work,
remember that OpenFold3 is not a docking engine.

## Colab MCP bridge (opt-in, not in `.mcp.json`)

The `colab` server is not included in `.mcp.json` by default so MCP clients
do not attempt to launch an unpinned `uvx` repository command on startup. If
you want interactive Colab MCP sessions, add this opt-in snippet locally only
with `uv` installed, an MCP client that supports
`notifications/tools/list_changed` and runs locally, and a Colab notebook open
in the browser (pin a commit SHA rather than tracking an unpinned branch when
reproducing):

```json
"colab": {
  "command": "uvx",
  "args": ["git+https://github.com/googlecolab/colab-mcp@<COMMIT_SHA>"],
  "timeout": 30000
}
```

See <https://github.com/googlecolab/colab-mcp>. The server opens a scratch
notebook with a one-time proxy token and then adds/executes cells in that live
kernel. Without a live browser session the tools have nothing to proxy to.

The bridge is a convenience for interactive notebook work. It does not give
this container a persistent cloud queue, and it is not invoked by `regen`.
