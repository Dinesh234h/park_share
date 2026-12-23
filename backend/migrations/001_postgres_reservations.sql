-- Apply to a freshly initialized development database. Re-run safe.
-- Requires privilege to install btree_gist.
CREATE EXTENSION IF NOT EXISTS btree_gist;
DO $$ BEGIN
 IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname='parkshare_no_overlap' AND conrelid='bookings'::regclass) THEN
   ALTER TABLE bookings ADD CONSTRAINT parkshare_no_overlap
   EXCLUDE USING gist (space_id WITH =, tstzrange(start, "end", '[)') WITH &&)
   WHERE (status IN ('HELD','CONFIRMED','ACTIVE'));
 END IF;
END $$;
CREATE UNIQUE INDEX IF NOT EXISTS parkshare_one_active_bay ON bookings(space_id) WHERE status='ACTIVE';
