---
title: "EDEN guide"
type: handbook
domain: compute
parent: "[[Cluster ops]]"
tags: [handbook, hpc, eden, slurm]
created: 2026-11-28
updated: 2026-11-28
---
# EDEN guide

Scraped 2026-11-28 from the official sources below; re-check them when something fails.

| Source | URL |
|---|---|
| Wiki (EN pages partly missing; PL is complete) | https://hpc.mini.pw.edu.pl/dokuwiki/doku.php?id=pl:start |
| Hardware | https://hpc.mini.pw.edu.pl/description/ |
| Rules (regulamin, PL) | https://hpc.mini.pw.edu.pl/rules/ |
| Contact | https://hpc.mini.pw.edu.pl/contact/, MS Teams group `eden.mini` |

## Access

- Every user belongs to a **research group** led by a MiNI employee; the group name is the Slurm account (`-A <group>`).
- Students: ask a group leader (e.g. the supervisor) to request the account; new groups by e-mail to the HPC head (wiki page `pl:topics:grupy_badawcze`).
- **Course (teaching) access** is a separate regime: the course coordinator requests it ≥14 days ahead, it lasts one semester, and it covers only `stud-1..3` and their partitions. Other nodes need a research-group account or an admin exception.
- One account per person; never share passwords or SSH keys.

## Login

`~/.ssh/config` (the jump host is needed only outside the faculty network):

```text
Host mini
    HostName ssh.mini.pw.edu.pl
    User MINI_LOGIN
Host eden
    HostName eden.mini.pw.edu.pl
    User EDEN_LOGIN
    ProxyJump mini
```

Then `ssh eden`.

| Host | Login | Password |
|---|---|---|
| `mini` (`ssh.mini.pw.edu.pl`) | faculty (MiNI) login | faculty password; staff use the printing-system password |
| `eden` | EDEN login, sent when the group leader requests the account; may differ from the faculty login | EDEN password |

Jump host limits ([faculty SSH page](https://ww2.mini.pw.edu.pl/laboratorium/uslugi/usluga-ssh/)): Polish IP addresses only (report a blocked IP to the admin); **blocked after 3 failed logins**; 20 MB memory per user, so no computing there; tunnels only into the faculty network.

- `eden` is the **login node only**: no computation there. Compute nodes are reachable only through Slurm (no SSH to nodes).
- The faculty jump host (`ssh.mini.pw.edu.pl`) and `eden` are different servers; logins may differ.

## Hardware

| Node | GPUs | CPU cores | RAM | Notes |
|---|---|---|---|---|
| dgx-1 | 8x A100 40 GB | 128 | 2 TiB | local NVMe `/raid` |
| dgx-[2-4] | 8x A100 40 GB each | 128 | 1 TiB | local NVMe `/raid` |
| hopper | 8x H100 PCIe 80 GB | 64 | 1 TiB | |
| hopper-2 | 8x H200 140 GB | 112 | 2 TiB | also hosts the LLM service |
| pascal | 4x P100 16 GB | 36 | 0.5 TiB | old; CUDA PTX issues likely |
| sr-[1-3] | none | 48 | 3 TiB | CPU / big-memory jobs |
| stud-1 | none | 32 | 0.74 TiB | teaching |
| stud-[2-3] | 2x RTX 6000 Blackwell 95 GB each | 32 | 0.74 TiB | teaching |

Partition names: run `sinfo`; course accounts get only `student` (see below).

## Course accounts (student group)

From the admin's account e-mail to students (2026 winter semester):

| Item | Value |
|---|---|
| Login | first letter of the first name + surname, lowercase, Polish letters transliterated (Jan Wiśniewski → `jwisniewski`) |
| Password | sent separately as a one-time link: it can be opened **once** ("Yes, show me the note"), so save it immediately |
| Account (`-A`) | the course group name from the e-mail |
| Partition (`-p`) | `student` only; maximum job time **24 h** |
| Nodes | `stud-[1-3]`; `stud-2` and `stud-3` have 2x RTX 6000 each (`--gres=gpu:rtx6000:1`) |
| Limits per person | 72 CPUs, 2 RTX 6000 GPUs, 1 TiB memory, at most 20 jobs at once; higher limits or a reservation on justified request |
| Home | `/home2/faculty/<login>`, Lustre, shared by login and compute nodes; quota 200/220 GiB and 200k/220k files (soft/hard), 1-week grace |
| Group folder | `/mnt/evafs/groups/students` |
| Quota check | `lfs quota -hp <uid or gid> /mnt/evafs` (numbers from `id`) |
| Queue estimate | add `--test-only` to `srun` or `sbatch` |
| Live load | https://edenstatus.mini.pw.edu.pl/ |
| Training slides | https://pages.mini.pw.edu.pl/~kadlofm/misc/training_eden_en.pdf (partly outdated) |

- **No backup and no privacy protection: treat everything uploaded to EDEN as public.** Restricted or personal data does not belong there.
- Support: MS Teams group `eden.mini` (preferred by the admin); cluster news go to a mailing list all users are added to.

## Storage

| Path | What | Speed (dd, 1 GiB file) | Use for |
|---|---|---|---|
| `/home2/<group>/<login>` | shared DDN array (HDD), visible everywhere | ~670 MiB/s | code, envs, data, results |
| group space | shared per group; leader is responsible for cleanup | same array | shared data |
| `/scratch` | NVMe pool, visible everywhere, temporary | ~685 MiB/s | job-time temp files only |
| `/raid` on each DGX (`/mnt/workspace/dgx-N` on `eden`) | local NVMe RAID 0, not shared between nodes | ~1.3 GiB/s, much faster for many small files | heavy I/O, model caches, partial results |

- No guaranteed backup or privacy on any space; back up critical data yourself (LTO tape service on request). Clean local disks after jobs.
- Private space is deleted 3 months after the account expires. Student teaching data can be deleted without notice after the semester.

## Slurm essentials

| Command | Purpose |
|---|---|
| `sinfo` | partitions and node state |
| `sfree` | free resources now |
| `pestat` | node status and who uses them |
| `squeue -u $USER` | my jobs (`ST`: `R` running, `PD` pending) |
| `scancel JOBID` | stop a job |
| `scontrol show job JOBID` / `show node dgx-1` / `show reservations` | details, maintenance windows |
| `sshare -l`, `sacct -A <group>` | fair-share priority, job history |

Interactive (short tests only; dies with the SSH session unless run in `tmux`):

```bash
srun -p student -A GROUP --cpus-per-task=1 --mem=4G --time=00:30:00 --pty bash
srun -w dgx-3 -A GROUP --gres=gpu:1 --time=00:15:00 --pty bash   # options go BEFORE `bash`
```

Batch job template:

```bash
#!/usr/bin/env bash
#SBATCH --partition=PARTITION
#SBATCH --account=GROUP
#SBATCH --cpus-per-task=8
#SBATCH --gres=gpu:1
#SBATCH --mem=32G
#SBATCH --time=04:00:00          # always set: the default is the partition maximum (days)
#SBATCH --job-name=NAME
#SBATCH --output=slurm_logs/%x-%j.log
set -euo pipefail
srun python script.py
```

- `mkdir -p slurm_logs` first: Slurm does not create the log folder.
- Always request time, memory and GPUs explicitly. Without `--time`, the job waits behind any upcoming reservation and bills more.
- Priority uses FairShare: idle-but-allocated resources lower the group's priority. Size requests from a measured short run.

## Jupyter on a node

Submit a job that runs `jupyter-notebook --no-browser --port=PORT --ip=$(hostname -s)` (pick a free port above 1024), then tunnel:

```bash
ssh -L PORT:NODE:PORT eden   # host alias from ~/.ssh/config above
```

## LLM service (pilot)

- OpenAI-compatible endpoint `http://litellm.eden.mini.pw.edu.pl/v1` (chat/completions); model `google/gemma-4-31B-it` on one H200.
- API key on request to the HPC head. **All conversations are logged**: never send restricted or personal data.

## Rules that bind experiments

- Use only for the research or course purpose the account was granted for.
- Students may not store **sensitive, confidential or personal data** without explicit consent of the coordinator/supervisor **and** the HPC admins. Social-media text counts as personal data.
- No working around limits or queue configuration; no deliberate overload.
- Publications using EDEN results must include: "This research was carried out with the support of the High Performance Computing Center at Faculty of Mathematics and Information Science Warsaw University of Technology."

## Known pitfalls

- `CUDA_ERROR_UNSUPPORTED_PTX_VERSION`: code was built on another architecture; rebuild on the target node (A100 vs H100 vs P100).
- `srun ... --pty bash --time ...`: wrong order; `--time` goes to bash, not srun.
- Compute nodes may lack internet: download models and packages on the login node into a shared cache (`HF_HOME` on `/home2` or `/raid`) before submitting.

## This project on EDEN

| Item | State |
|---|---|
| Account | group `22-stud-2627-z`; the `student` partition refuses the user (not in Unix group `students`), so since 2026-12-10 jobs run on `short` (dgx A100, allowed for group `researchers`), with the user's consent; `srun` is missing or outdated on the dgx nodes, so job scripts call Python directly; check partitions, GPUs and limits before each run with `sinfo`, `sfree`, `sacctmgr show assoc user=$USER` and `sacctmgr show qos` (they differ from the admin's e-mail and change over time) |
| Login | works without a password through SSH keys and `~/.ssh/config` (Login section); the faculty login can differ from the EDEN one. The login node has Python 3.12 and internet but no uv or apptainer |
| Restricted data | cleared 2026-12-10: the team confirmed consent from the people the Zenodo terms and the EDEN rules require, so MultiClaim may be uploaded. Keep it in `~/data` with mode `700` (owner only), never in the group folder (risk R3) |
| Container | `apptainer.def` builds the environment; `data/` is bind-mounted at run time, never baked in |
| Models | in `~/.cache/huggingface` since 2026-12-10 (e5 and mmlw at the revisions pinned in `scripts/poc_dense.py`, bge-reranker-v2-m3 at `953dc6f`); jobs run with `HF_HUB_OFFLINE=1` |
| Job scripts | `scripts/eden.sbatch` runs one PoC script with the `uv` environment `.venv` of the clone `~/temporal-fact-checked-retrieval-eval`; `data/raw` there links to `~/data/raw`. The login node CPU lacks x86-64-v2, so NumPy (and anything using it) runs only on compute nodes |
| Acknowledgement | add the HPC sentence above to any paper using EDEN results |
