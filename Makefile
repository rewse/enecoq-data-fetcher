.PHONY: help release-patch release-minor release-major

help:
	@echo "Available commands:"
	@echo "  make release-patch  - Tag the next patch version (x.x.1) and push the tag"
	@echo "  make release-minor  - Tag the next minor version (x.1.0) and push the tag"
	@echo "  make release-major  - Tag the next major version (1.0.0) and push the tag"

release-patch:
	@./scripts/bump_version.sh patch --push

release-minor:
	@./scripts/bump_version.sh minor --push

release-major:
	@./scripts/bump_version.sh major --push
