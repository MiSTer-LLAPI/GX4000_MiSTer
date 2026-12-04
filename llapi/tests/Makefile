# Register the LLAPI regression with the fork's existing selection machinery.
.PHONY: functional-test list-tests
list-tests:
	@echo functional-test
functional-test:
	python3 -B run_tests.py $(if $(LLAPI_TEST_OUTPUT),--output "$(LLAPI_TEST_OUTPUT)",)
