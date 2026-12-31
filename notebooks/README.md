# Notebook overflow pattern

Notebooks here are **manual, on-demand Colab routes**, not part of the MCP
server or Research Desk. They exist for the case where a job will not fit the
16 GB laptop GPU and an interactive A100/H100-class session is the point.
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
- pip-installs `openfold3==0.4.2` and downloads the pinned
  `of3-ob-2025-06-30-174k.pt` parameters with anonymous S3 access;
- runs one diffusion sample with the MSA server disabled;
- zips the output and prints its hash for download.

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
