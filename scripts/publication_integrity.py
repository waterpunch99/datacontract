"""Verify public revisions and path changes for specific archived registrations."""
import hashlib
import json


MIGRATION_PATH = 'research/publication_migration.json'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


class PublicationIntegrity:
    def __init__(self, root, registration):
        self.root = root
        self.revisions = {}
        self.renamed_paths = {}
        migration_file = root / MIGRATION_PATH
        if migration_file.is_file():
            migration = json.loads(migration_file.read_text(encoding='utf-8'))
            name = registration.relative_to(root).as_posix()
            if migration['historical_registrations'].get(name) == sha(registration):
                self.revisions = migration['revised_files']
                self.renamed_paths = migration.get('renamed_paths', {})

    def current_path(self, path):
        for previous, current in self.renamed_paths.items():
            if path == previous or path.startswith(previous + '/'):
                return current + path[len(previous):]
        return path

    def match(self, path, expected):
        path = self.current_path(path)
        candidate = self.root / path
        if not candidate.is_file():
            return None
        actual = sha(candidate)
        if actual == expected:
            return 'registered_bytes'
        revision = self.revisions.get(path)
        if revision == {'before_sha256': expected, 'after_sha256': actual}:
            return 'recorded_publication_revision'
        return None
