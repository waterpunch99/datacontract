.PHONY: reproduce test docs protocol-check model model-check contract-test model-docs experiment-test experiment-prepare experiment-plan experiment-oracles experiment-run implementation-docs results-check results-analysis analysis-test

# Source preparation, profiling, verification and documentation.
reproduce:
	python3 scripts/prepare.py
	python3 scripts/read_bundled_guide.py
	python3 scripts/profile.py
	python3 scripts/verify.py
	python3 scripts/render_docs.py

test:
	python3 scripts/verify.py

docs:
	python3 scripts/render_docs.py

protocol-check:
	python3 scripts/check_protocol.py

# Canonical model build and documentation.
model: protocol-check contract-test
	python3 scripts/build_model.py
	python3 scripts/render_model_docs.py

model-check:
	python3 scripts/validate_model.py

contract-test:
	python3 scripts/test_contract.py

model-docs:
	python3 scripts/render_model_docs.py

# Software tests, input registration and planning.
experiment-test:
	python3 scripts/test_experiments.py

experiment-prepare: protocol-check contract-test experiment-test
	python3 scripts/prepare_experiments.py
	python3 scripts/run_experiments.py

experiment-plan:
	python3 scripts/run_experiments.py

# Explicit full-data oracle and comparison commands.
experiment-oracles:
	python3 scripts/run_experiments.py --oracles-only

experiment-run:
	python3 scripts/run_experiments.py --execute $(if $(REVIEW_ATTESTATION),--review-attestation "$(REVIEW_ATTESTATION)")

implementation-docs:
	python3 scripts/render_experiment_docs.py

# RUN_ID must name an explicit completed full comparison.
results-check:
	@test -n "$(RUN_ID)" || (echo 'Specify RUN_ID=<completed-run-id>'; exit 2)
	python3 scripts/verify_results.py --run-id "$(RUN_ID)"

results-analysis:
	@test -n "$(RUN_ID)" || (echo 'Specify RUN_ID=<verified-completed-run-id>'; exit 2)
	python3 scripts/analyze_results.py --run-id "$(RUN_ID)"

analysis-test:
	python3 scripts/test_analysis.py
