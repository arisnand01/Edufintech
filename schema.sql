
-- EduFintech schema (PostgreSQL)

CREATE TABLE IF NOT EXISTS "user" (
  id serial PRIMARY KEY,
  username varchar(120) UNIQUE NOT NULL,
  role varchar(50),
  password varchar(200) NOT NULL
);

CREATE TABLE IF NOT EXISTS transaction (
  id serial PRIMARY KEY,
  type varchar(20),
  amount integer,
  category varchar(120),
  receipt varchar(300),
  status varchar(20) default 'PENDING',
  created_at timestamp default now()
);

CREATE TABLE IF NOT EXISTS activity_log (
  id serial PRIMARY KEY,
  user_id integer,
  action varchar(300),
  created_at timestamp default now()
);
