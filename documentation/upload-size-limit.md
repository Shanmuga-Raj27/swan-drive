# Upload size limit (50 MB)

Uploads are capped at `MAX_UPLOAD_SIZE_BYTES` (default 50 MiB, configurable via environment) and enforced in two places:

- `POST /files/upload-url` rejects a declared `fileSize` over the limit with HTTP 413 before issuing a presigned URL, and signs the exact declared `ContentLength` into the presigned PUT so storage rejects a larger body. The frontend sends `file.size` as `fileSize`.
- `POST /files/upload-complete` verifies the stored object's actual size from S3 metadata (the declared size may be omitted or wrong). Oversized objects are deleted from storage, the pending database record is removed, and the request is rejected with HTTP 413.

Tests: `backend/tests/integration/routes/test_upload_file.py` covers declared-size rejection, the at-limit boundary (including signed content length), and oversized stored-object rejection with cleanup.
