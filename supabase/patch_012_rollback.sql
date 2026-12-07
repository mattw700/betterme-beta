-- Undo patch 012. Delete the pictures first in Dashboard > Storage > announcements if any were uploaded
-- (Supabase will not drop a bucket that still has files).
drop policy if exists ann_img_write on storage.objects;
delete from storage.buckets where id = 'announcements';
drop table if exists public.announcements;
