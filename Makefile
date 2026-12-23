# Workspace Makefile.
#
# Repositories, URLs and pins live in repos.yaml (read through scripts/repos.sh) and are
# mirrored in AGENTS.md and docs/mapping.md. `make status` fails if a ref/ repo drifts off
# its pin; `make bootstrap` recreates the whole workspace on a fresh machine.

REPOS         := scripts/repos.sh
WORKSPACE     := $(notdir $(CURDIR))


.DEFAULT_GOAL := help
.PHONY: help bootstrap pull status status-short pins diff log spec spec-check spec-check-upgrade spec-upgrade spec-in-term spec-check-in-term spec-quantum spec-check-quantum spec-fees spec-check-fees spec-prefix spec-check-prefix spec-beta3 spec-check-beta3 spec-beta4 spec-check-beta4 spec-yugen spec-check-yugen spec-freemove spec-check-freemove spec-pqready spec-check-pqready spec-beta7 spec-check-beta7 release-train-check

help: ## Show this help
	@printf '\033[1m$(WORKSPACE)\033[0m\n\n'
	@grep -hE '^[a-z-]+:.*?## ' $(MAKEFILE_LIST) \
		| sort \
		| awk -F':.*?## ' '{printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'
	@printf '\n  \033[2mrepos.yaml:'; for r in $$($(REPOS) list); do \
		case "$$($(REPOS) get $$r role)" in \
			reference) v=$$($(REPOS) get $$r tag); [ -n "$$v" ] || v=$$($(REPOS) get $$r commit) ;; \
			fork) v="$$($(REPOS) get $$r branch) off $$($(REPOS) get $$r base)" ;; \
			*) v="$$($(REPOS) get $$r branch)" ;; esac; \
		printf '\n    %-18s %s' "$$r" "$$v"; done; printf '\033[0m\n'

bootstrap: ## Clone every repo in repos.yaml at its pin and create .venv (SSH=1 for pushable fork clones)
	@scripts/bootstrap.sh $(if $(SSH),--ssh) $(if $(NOVENV),--no-venv) $(if $(DRY),--dry-run)

pull: ## Fast-forward every repo from its remote (never merges, rebases or discards; NOREF=1 skips ref/)
	@scripts/pull.sh $(if $(DRY),--dry-run) $(if $(NOREF),--no-ref) $(if $(SHORT),--short)

status: ## git status for the workspace and every repo in repos.yaml: fetches origin, reports ahead/behind, verifies pins and the generated spec (NOFETCH=1 to skip the fetch)
	@scripts/repo-status.sh && scripts/extract-spec.sh --check

status-short: ## Same as status, without the per-file listing
	@scripts/repo-status.sh --short && scripts/extract-spec.sh --check

spec: ## Regenerate docs/spec/yellowback-spec.md, the fork copy and both rpc-contract copies from the plan; kogany/doc gets ycash6's copies (EXTRACT_SPEC_KOGANY_DIR)
	@scripts/extract-spec.sh

spec-check: ## Fail if any generated spec/contract copy is stale vs the plan, kogany/doc's included (run by `make status`); a client copy exactly one rpcversion behind its node is SKIPPED loudly, and the release train (release-train-check) is the gate that refuses it
	@scripts/extract-spec.sh --check

spec-check-upgrade: ## Same for the upgrade/vault line's copies only, in the main trees (EXTRACT_SPEC_*_DIR override; trees not on the upgrade line skipped)
	@scripts/extract-spec.sh --check-upgrade

spec-upgrade: ## Write the upgrade/vault line's copies (spec from the upgrade plan §10 + §15, contract) into the trees spec-check-upgrade checks
	@scripts/extract-spec.sh --write-upgrade

spec-check-in-term: ## The in-term line's copies (upgrade/vault since 2026-10-09; default the main trees; EXTRACT_SPEC_*_DIR override)
	@scripts/extract-spec.sh --check-in-term

spec-in-term: ## Write the in-term line's copies (upgrade plan §10 + §15 with the in-term plan's IT-8 and §3-§4 overlay; contract + its §4.1 delta)
	@scripts/extract-spec.sh --write-in-term

spec-check-quantum: ## The quantum line's copies (upgrade/quantum-vaults, rpcversion 7; default the main trees, EXTRACT_SPEC_*_DIR override)
	@scripts/extract-spec.sh --check-quantum

spec-quantum: ## Write the quantum line's copies (the in-term spec; the contract with docs/plans/yellowback-quantum-rpc-delta.md §4.10)
	@scripts/extract-spec.sh --write-quantum

spec-check-fees: ## The fees line's copies (the quantum line after D-Q-23/24/25, rpcversion 8; default the main trees, EXTRACT_SPEC_*_DIR override; trees below 8 skipped)
	@scripts/extract-spec.sh --check-fees

spec-fees: ## Write the fees line's copies (the in-term spec; the quantum contract with docs/plans/yellowback-quantum-fees-rpc-delta.md §4.11)
	@scripts/extract-spec.sh --write-fees

spec-check-prefix: ## The prefix line's copies (the fees line after D-9, rpcversion 9; default the main trees, EXTRACT_SPEC_*_DIR override; trees below 9 skipped)
	@scripts/extract-spec.sh --check-prefix

spec-prefix: ## Write the prefix line's copies (the fees contract with docs/plans/yellowback-pq-prefix-rpc-delta.md §4.12)
	@scripts/extract-spec.sh --write-prefix

spec-check-beta3: ## The beta3 line's copies (the prefix line after the beta3 run, rpcversion 10; default the main trees, EXTRACT_SPEC_*_DIR override; trees below 10 skipped)
	@scripts/extract-spec.sh --check-beta3

spec-beta3: ## Write the beta3 line's copies (the prefix contract with docs/plans/beta3/rpc-contract-delta.md §4.13)
	@scripts/extract-spec.sh --write-beta3

spec-check-beta4: ## The beta4 line's copies (the beta3 line after tag v2, rpcversion 11; default the main trees, EXTRACT_SPEC_*_DIR override; trees below 11 skipped)
	@scripts/extract-spec.sh --check-beta4

spec-beta4: ## Write the beta4 line's copies (the beta3 contract with docs/plans/beta4/rpc-contract-delta.md §4.14)
	@scripts/extract-spec.sh --write-beta4

spec-check-yugen: ## The yugen line's copies (rpcversion 12, the Yugen RPCs; default the main trees, EXTRACT_SPEC_*_DIR override; other trees skipped)
	@scripts/extract-spec.sh --check-yugen

spec-yugen: ## Write the yugen line's copies (the beta4 contract with docs/plans/pqready/rpc-contract-delta.md §4.15)
	@scripts/extract-spec.sh --write-yugen

spec-check-freemove: ## The freemove line's copies (rpcversion 13, Yugen free movement; default the main trees, EXTRACT_SPEC_*_DIR override; other trees skipped)
	@scripts/extract-spec.sh --check-freemove

spec-freemove: ## Write the freemove line's copies (the yugen contract with docs/plans/pqready/rpc-contract-delta.md §4.16)
	@scripts/extract-spec.sh --write-freemove

spec-check-pqready: ## The pqready line's copies (rpcversion 14, the PQREADY coinbase rule; default the main trees, EXTRACT_SPEC_*_DIR override; other trees skipped)
	@scripts/extract-spec.sh --check-pqready

spec-pqready: ## Write the pqready line's copies (the freemove contract with docs/plans/pqready/rpc-contract-delta.md §4.17)
	@scripts/extract-spec.sh --write-pqready

spec-check-beta7: ## The beta7 line's copies (rpcversion 15, the post-quantum features of 6.25.0-beta7; default the main trees, EXTRACT_SPEC_*_DIR override; other trees skipped)
	@scripts/extract-spec.sh --check-beta7

spec-beta7: ## Write the beta7 line's copies (the pqready contract with docs/plans/pqready/rpc-contract-delta.md §4.18)
	@scripts/extract-spec.sh --write-beta7

release-train-check: ## Check every releases/v*.yaml: shape, commits on upgrade/vault, tags, rpcversion, contract copies (testnet plan §5.4; OFFLINE=1: shape only)
	@python3 scripts/release-train.py check $(if $(OFFLINE),,--online)

rpc-docs: ## Build the RPC documentation site (rpc.ycash.team) into rpc-docs/_site from rpc-docs/versions/
	@python3 rpc-docs/build.py

rpc-docs-serve: rpc-docs ## Build the RPC docs and serve them on http://localhost:8001 (PORT=)
	@python3 -m http.server $(or $(PORT),8001) --bind 127.0.0.1 -d rpc-docs/_site

rpc-docs-test: ## The RPC docs generator's unit tests (offline)
	@python3 rpc-docs/test_rpc_docs.py -v

rpc-docs-capture: ## Snapshot a release's RPC help: VERSION=v6.22.0-rc1 and IMAGE=ghcr.io/... or BIN=<dir> COMMIT=<sha> (NODE_REPO=ycash6)
	@test -n "$(VERSION)" || { echo "VERSION=vX.Y.Z[-betaN|-rcN] is required" >&2; exit 2; }
	@python3 rpc-docs/capture.py "$(VERSION)" --node-repo "$(or $(NODE_REPO),ycash6)" \
		$(if $(IMAGE),--image "$(IMAGE)",--bin-dir "$(BIN)") $(if $(COMMIT),--commit "$(COMMIT)") \
		$(if $(MISMATCH),--allow-commit-mismatch "$(MISMATCH)")

pins: ## Print just the current HEAD of each repo (machine-readable)
	@printf '%-18s %-32s %s\n' repo ref commit
	@printf '%-18s %-32s %s\n' workspace "$$(git rev-parse --abbrev-ref HEAD)" "$$(git rev-parse --short HEAD)"
	@for r in $$($(REPOS) list); do \
		if [ "$$($(REPOS) get $$r role)" = reference ]; then ref=$$(git -C $$r describe --tags 2>/dev/null || echo 'commit (no tags)'); \
		else ref=$$(git -C $$r rev-parse --abbrev-ref HEAD); fi; \
		printf '%-18s %-32s %s\n' "$$r" "$$ref" "$$(git -C $$r rev-parse --short HEAD)"; \
	done

# Every fork (role `fork` in repos.yaml), each with its own branch and baseline: the v4.5.0 forks are on
# feature/yellowback-price-attest, the v6.20.0 forks (ycash6, librustzcash6) on feature/yellowback, kogany (the
# Zakura line) on upgrade/vault off kogany-legacy.
FORKS := $(shell for r in $$($(REPOS) list); do [ "$$($(REPOS) get $$r role)" = fork ] && printf '%s ' "$$r"; done)

diff: ## Fork deltas: every fork vs its -legacy baseline (the app repos have none)
	@for f in $(FORKS); do b="$$($(REPOS) get $$f base)"; br="$$($(REPOS) get $$f branch)"; \
	printf '\033[1m%s\033[0m\n' "$$f"; \
	out="$$(git -C $$f diff --stat "$$b...$$br")"; \
	if [ -n "$$out" ]; then printf '%s\n' "$$out"; \
	else printf '  \033[2mno changes vs %s\033[0m\n' "$$b"; fi; done

log: ## Commits on each fork branch not in its baseline (the app repos have none)
	@for f in $(FORKS); do b="$$($(REPOS) get $$f base)"; br="$$($(REPOS) get $$f branch)"; \
	printf '\033[1m%s\033[0m\n' "$$f"; \
	out="$$(git -C $$f log --oneline --no-merges "$$b..$$br")"; \
	if [ -n "$$out" ]; then printf '%s\n' "$$out"; \
	else printf '  \033[2mno commits on %s beyond %s\033[0m\n' "$$br" "$$b"; fi; done
