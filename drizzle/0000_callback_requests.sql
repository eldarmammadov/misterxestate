CREATE TABLE callback_requests (
  id INTEGER PRIMARY KEY,
  service TEXT NOT NULL CHECK (service IN ('villa', 'watch', 'rental', 'decoration', 'real_estate')),
  phone TEXT NOT NULL,
  created_at INTEGER NOT NULL
);
--> statement-breakpoint
CREATE INDEX callback_requests_dedup ON callback_requests (service, phone, created_at);
