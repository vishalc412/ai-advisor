-- NWF-212: show the delivery estimate on each quote
ALTER TABLE quotes ADD COLUMN eta_days integer;
UPDATE quotes SET eta_days = 3 WHERE eta_days IS NULL;
ALTER TABLE quotes ALTER COLUMN eta_days SET NOT NULL;
