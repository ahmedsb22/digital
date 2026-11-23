ALTER TABLE tickets ADD COLUMN IF NOT EXISTS attachment_urls TEXT[] DEFAULT '{}';
