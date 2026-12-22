"""Static files with the content hash in their URL (learn.3f2a9c1b7e4d.css).

Every change gets a new URL, so browsers and the service worker never show an old
CSS/JS/picture, while unchanged files stay cached for a year. `collectstatic` writes the
manifest (staticfiles/staticfiles.json); without it, or for a file missing from it, the
plain URL is used, so a page never breaks over a hash.
"""
from django.contrib.staticfiles.storage import StaticFilesStorage
from whitenoise.storage import CompressedManifestStaticFilesStorage


class HashedStaticFilesStorage(CompressedManifestStaticFilesStorage):
    # Leave url(...) inside CSS as written: those files keep their plain names too,
    # and a broken reference cannot stop collectstatic.
    patterns = ()
    manifest_strict = True

    def url(self, name, force=False):
        if not self.hashed_files:  # collectstatic has not been run
            return StaticFilesStorage.url(self, name)
        try:
            return super().url(name, force)
        except ValueError:  # not in the manifest
            return StaticFilesStorage.url(self, name)
