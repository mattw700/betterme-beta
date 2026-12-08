-- Undo patch 017.
drop function if exists public.cancel_class_note(uuid, text);
drop function if exists public._cancel_class_core(uuid, text);
