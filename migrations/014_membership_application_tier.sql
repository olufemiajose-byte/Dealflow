-- Persist the membership tier chosen on the public application.
alter table membership_applications
  add column if not exists tier text not null default 'private';
