# Related-work additions (2026-12-02)

These are seven works that the research files (`research/03_synthesis/E_threats_and_bar.md`, `research/02_digest/*.md`, `research/03_synthesis/C_rsi_idea_bank.md`) say reviewers will expect.
- All seven were identified and verified against primary records, and all seven are now in `paper/refs.bib`. None was skipped.
- Each entry below gives one sentence (≤ 35 words) for §2, with the verified venue status. Verification sources are in `paper/CITATIONS.md` §7.
- The draft itself was not edited.

## Agent memory

**MemEvolve**: `zhang2026memevolve`. ICML 2026 (PMLR 306), verified.
> MemEvolve meta-evolves generic memory architectures over agent trajectories and distilled experience; we keep the architecture simple and change what is stored (measurements) and how it is keyed (design factor, mechanistic role).

**Dynamic Cheatsheet**: `suzgun2026cheatsheet`. EACL 2026, long papers, verified.
> Dynamic Cheatsheet keeps a self-curated, label-free memory of strategies and code snippets; we store measured outcomes instead, because no model can check by itself whether a reaction condition works.

**RAG in a Trenchcoat: When Minimal Memory Is Enough for Agentic Systems, and When It Isn't**: `liu2026trenchcoat`. NeurIPS 2026 poster, verified.
> Its minimal BM25-plus-cosine memory matches state-of-the-art agent memories within bootstrap CIs, which makes it the similarity-keyed baseline that a factor- and role-indexed memory must beat.

**MEMIG**: `jang2026memig`. arXiv preprint, cited as such.
- Its ICLR 2027 submission was withdrawn.
- A NeurIPS 2026 workshop poster (AgenticLS) also exists. That is not an archival venue, so it is not cited.
> MEMIG, the closest in spirit, stores oracle-measured effects under domain-grounded identifiers for antibody optimisation; our index is instead the mechanistic role of each design factor, and LLM-proposed roles must first pass a data gate.

## Cross-campaign and LLM-assisted optimisation

**SciSelect-Gym**: `tang2026sciselect`. arXiv preprint. Its arXiv comment says "Under journal review".
> SciSelect-Gym gives an LLM completed AL/BO campaign records to choose surrogate and acquisition configurations for held-out molecular datasets; we transfer measured condition effects, not configurations, across reaction campaigns, routed by mechanistic role.

**GOLLuM**: `rankovic2026gollum`. Nature Machine Intelligence 8(9), 2026, verified.
- The journal title does not contain the name "GOLLuM". Cite it as "GOLLuM (Ranković et al., 2026)".
- An earlier version appeared at the ICLR 2025 World Models workshop.
> GOLLuM trains LLM embeddings with a Gaussian-process objective to optimise within a campaign from ten initial experiments; we address transfer across campaigns, carrying measurements routed by design factor and mechanistic role.

**ChemBOMAS**: `han2025chembomas`. arXiv preprint.
- Its ICLR 2026 submission was rejected. That version had a longer title and a different author order.
> ChemBOMAS uses retrieval-augmented LLM knowledge to partition the search space and LLM-generated pseudo-data to start BO; we also draw on LLM chemistry knowledge, but only as role hypotheses that a leave-one-campaign-out gate must accept.

## Caveats on the sentences

- Each sentence describes the other work only as far as its abstract goes. They do not say what the other work lacks, because I did not check their full texts.
- The research files also say these things, but I did not re-check them, so the sentences leave them out:
  - "GOLLuM refits per campaign";
  - "MEMIG has no held-out campaign families".
- The GOLLuM abstract says 23 tasks. `research/02_digest/bench_design_opt.md` says 19 tasks across 8 data folders. If §2 or §6 quotes a task count, use the journal's number.
