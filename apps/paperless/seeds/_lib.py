"""Shared helpers for Paperless-ngx task seeds (run with `manage.py shell` by start.sh
taskseed, before any agent exists). Everything goes through the app's own models.

Documents are plain text (mime text/plain), so nothing needs OCR: the original is written
to media/documents/originals with its real checksum, plus a rendered thumbnail; start.sh
rebuilds the search index afterward.
"""
import datetime
import textwrap

from asgiref.local import Local
from django.conf import settings
from django.core import cache as _cache

# Seeds run with only the DB up (apps/lib/build_task_snapshot.sh), but Paperless caches in
# Redis (tag trees via django-treenode, among others). Use process-local caches instead;
# every episode starts with an empty Redis, so nothing stale carries over.
settings.CACHES = {alias: {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
                   for alias in settings.CACHES}
_cache.caches.__dict__.pop("settings", None)
_cache.caches._settings = None
_cache.caches._connections = Local(_cache.caches.thread_critical)
from django.contrib.auth.models import User
from documents.models import (Correspondent, CustomField, CustomFieldInstance, Document,
                              DocumentType, MatchingModel, Tag, UiSettings)
from documents.utils import compute_checksum

NONE = MatchingModel.MATCH_NONE
_ADDED = datetime.datetime(2026, 9, 1, 9, 0, tzinfo=datetime.timezone.utc)


def owner():
    return User.objects.get(username="tess.holm")


def tag(name, parent=None, color="#a6cee3", inbox=False):
    t = Tag.objects.create(name=name, color=color, is_inbox_tag=inbox,
                           matching_algorithm=NONE, owner=owner())
    if parent is not None:
        t.tn_parent = parent
        t.save()
    return t


def correspondent(name):
    return Correspondent.objects.create(name=name, matching_algorithm=NONE, owner=owner())


def doctype(name):
    return DocumentType.objects.create(name=name, matching_algorithm=NONE, owner=owner())


def doclink_field(name):
    return CustomField.objects.create(name=name, data_type=CustomField.FieldDataType.DOCUMENTLINK)


def _thumbnail(doc, title, content):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (400, 560), "white")
    draw = ImageDraw.Draw(img)
    lines = [title, ""] + [w for para in content.splitlines() for w in (textwrap.wrap(para, 48) or [""])]
    for i, line in enumerate(lines[:34]):
        draw.text((16, 16 + i * 15), line, fill="black")
    settings.THUMBNAIL_DIR.mkdir(parents=True, exist_ok=True)
    img.save(doc.thumbnail_path, "WEBP")


def document(title, content, created, correspondent=None, document_type=None, tags=(),
             added_offset=0):
    """A stored plain-text document, as if consumed. created: 'YYYY-MM-DD'."""
    doc = Document.objects.create(
        title=title, content=content, mime_type="text/plain", checksum="pending",
        created=datetime.date.fromisoformat(created), correspondent=correspondent,
        document_type=document_type, owner=owner(), page_count=1,
        added=_ADDED + datetime.timedelta(minutes=added_offset),
        original_filename=f"{title.lower().replace(' ', '_')}.txt")
    fname = f"{doc.pk:07}.txt"
    path = settings.ORIGINALS_DIR / fname
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"{title}\n\n{content}\n")
    # queryset update: no post_save file-moving handler on a half-made document
    Document.objects.filter(pk=doc.pk).update(filename=fname, checksum=compute_checksum(path))
    doc.refresh_from_db()
    if tags:
        doc.tags.add(*tags)
    _thumbnail(doc, title, content)
    return doc


def set_link(doc, field, targets):
    CustomFieldInstance.objects.create(document=doc, field=field,
                                       value_document_ids=[t.pk for t in targets])


def ui_settings(**paths):
    """Merge UI settings for the test user, e.g. ui_settings(**{
    'general-settings:document-editing:remove-inbox-tags': True})."""
    us, _ = UiSettings.objects.get_or_create(user=owner(), defaults={"settings": {}})
    s = us.settings or {}
    for key, value in paths.items():
        node = s
        # the frontend's own mapping (settings.service.ts set()): drop the
        # general-settings prefix, '-' -> '_'
        parts = key.replace("general-settings:", "").replace("-", "_").split(":")
        for p in parts[:-1]:
            node = node.setdefault(p, {})
        node[parts[-1]] = value
    us.settings = s
    us.save()
