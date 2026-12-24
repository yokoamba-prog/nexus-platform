# NEXUS Release Management

## Version format

NEXUS follows Semantic Versioning:

MAJOR.MINOR.PATCH

During early development, the 0.x series is used.

## Release process

1. Complete implementation.
2. Run the complete quality gate.
3. Review CHANGELOG.md.
4. Update project version.
5. Create a Git release tag.
6. Verify release artifacts.
7. Publish release notes.

## Tag format

v0.1.0
v0.2.0
v0.2.1

Do not create a release tag while required quality
checks are failing.
