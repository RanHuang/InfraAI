# InfraAI GPU Dependency Cleanup Design

## Background

InfraAI is transitioning toward single-node CPU AI Agent infrastructure. The
repository currently contains enabled NVIDIA components and inactive local
model modules that depend on CUDA, GPU inventory, or CUDA-specific Python
environments. They make the default deployment path unsuitable for a CPU-only
host.

This phase removes those repository dependencies before a separate phase
designs and implements the CPU runtime stack. It changes repository source and
documentation only. It does not connect to deployment machines or uninstall
anything from existing hosts.

## Goal

Remove every GPU, CUDA, NVIDIA, and local model runtime dependency from the
repository while retaining the reusable infrastructure modules needed for the
next CPU runtime phase.

## Non-Goals

- Do not connect to, modify, or uninstall software from deployment machines.
- Do not add Langfuse, PostgreSQL, Redis, MinIO, Docker changes, or other CPU
  runtime components.
- Do not redesign the component traversal or deployment state behavior in
  `install.sh`, `download.sh`, or `configure.sh`.
- Do not remove `base`, `docker`, `registry`, `python_base`, or `qdrant`.
- Do not change component versions or download URLs except to eliminate
  deleted GPU-specific Qdrant variables and artifacts.

## Cleanup Scope

Delete these component directories in full:

- `modules/nvidia_container/`
- `modules/nvidia_cuda/`
- `modules/python_conda/`
- `modules/vllm/`
- `modules/llm-single/`
- `modules/embedding/`
- `modules/reranker/`
- `modules/ollama/`

These directories collectively provide the NVIDIA driver and container
runtime, CUDA, CUDA-oriented Conda and PyTorch environment, and local model
inference, embedding, reranking, and Ollama services. Ollama is removed by
product decision even though it can support CPU execution because no local
model runtime remains in this phase.

## Retained Infrastructure

The repository retains only infrastructure components suitable for a later CPU
runtime design:

- `base`
- `docker`
- `registry`
- `python_base`
- `qdrant`

`modules.list` must list only retained components. It may keep components
disabled with comments, but it must not reference a deleted module.

## Inventory and Qdrant

Remove the empty `gpu` group from `ansible/inventory/children.yaml`. The
existing `base`, `docker`, and `registry` inventory configuration remains
unchanged.

Qdrant remains an infrastructure component, but its current variables select
between CPU and GPU archives through `gpu_enabled`. Replace that conditional
model with the existing CPU archive value as the sole `qdrant_pkg`. Remove
`gpu_enabled` and the GPU archive variable. No Qdrant service behavior or
deployment flow changes in this phase.

## Documentation and Governance

Update the README so it states that GPU dependencies and local model runtimes
have been removed from the repository. Its component table and supplementary
notes must no longer mention CUDA, NVIDIA Container Toolkit, Miniconda,
vLLM, LLM models, or Ollama.

Update `AGENTS.md` and the test-environment guide to state that GPU cleanup is
complete and that CPU runtime migration is the next separate phase. Historical
design records remain immutable; they may describe the completed cleanup as a
past planned stage and are not rewritten.

## Testing and Acceptance Criteria

Extend the existing release-package test suite with static assertions that:

1. Deleted module directories do not exist.
2. `modules.list` and inventory do not contain GPU, CUDA, NVIDIA, or deleted
   model component references.
3. Qdrant uses a single CPU package variable and has no GPU selection
   variables.
4. User-facing README and active governance guides contain no stale component
   claims and identify CPU runtime migration as a future phase.
5. The generated release archive contains none of the deleted module paths.

Run `python3 -m pytest tests -v`, `bash tools/verify_release.sh`, and
`git diff --check`. Archive verification is local and must not download
artifacts, call Ansible, or contact remote hosts.

## Follow-Up Phase

After this cleanup is merged and verified, separately design the single-node
CPU runtime stack. That design will decide the components, artifact hashes,
inventory requirements, Ansible roles, and deployment validation for
Langfuse and its dependencies.
