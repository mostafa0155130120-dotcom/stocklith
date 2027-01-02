-- Provision a dedicated schema named stock. Run migrations as a separate owner.
SET search_path=stock;
CREATE TABLE IF NOT EXISTS shops(id uuid PRIMARY KEY, name text NOT NULL, seq bigint NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS redeemed(digest text PRIMARY KEY, shop uuid REFERENCES shops, used timestamptz DEFAULT now());
CREATE TABLE IF NOT EXISTS users(id uuid PRIMARY KEY, shop uuid REFERENCES shops, login text UNIQUE NOT NULL, password text NOT NULL, role text CHECK(role IN ('owner','manager','seller','viewer')), active boolean DEFAULT true);
-- The previous global login remains valid for owners and pre-existing staff only.
ALTER TABLE users ADD COLUMN IF NOT EXISTS staff_login text;
CREATE UNIQUE INDEX IF NOT EXISTS staff_per_shop ON users(shop,staff_login) WHERE staff_login IS NOT NULL;
CREATE TABLE IF NOT EXISTS sessions(token text PRIMARY KEY, uid uuid REFERENCES users, expires timestamptz NOT NULL);
CREATE TABLE IF NOT EXISTS branches(shop uuid REFERENCES shops,id uuid,name text NOT NULL,PRIMARY KEY(shop,id),UNIQUE(shop,name));
CREATE TABLE IF NOT EXISTS products(shop uuid REFERENCES shops,id uuid,code text NOT NULL,name text NOT NULL,category text NOT NULL,brand text DEFAULT '',price bigint CHECK(price>=0),cost bigint CHECK(cost>=0),attrs jsonb NOT NULL DEFAULT '{}',version bigint DEFAULT 1,PRIMARY KEY(shop,id));
CREATE UNIQUE INDEX IF NOT EXISTS codes ON products(shop,lower(code)) WHERE code<>'';
-- Equality on the original SKU can use this index even with forced RLS.
CREATE INDEX IF NOT EXISTS sku_lookup ON products(shop,code) WHERE code<>'';
CREATE TABLE IF NOT EXISTS balances(shop uuid,branch uuid,product uuid,qty integer CHECK(qty>=0),version bigint DEFAULT 1,PRIMARY KEY(shop,branch,product),FOREIGN KEY(shop,product) REFERENCES products,FOREIGN KEY(shop,branch) REFERENCES branches);
CREATE TABLE IF NOT EXISTS events(shop uuid REFERENCES shops,seq bigint,command uuid,actor uuid NOT NULL,kind text NOT NULL,digest text NOT NULL,payload jsonb NOT NULL,posted timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(shop,seq),UNIQUE(shop,command));
CREATE TABLE IF NOT EXISTS imports(shop uuid REFERENCES shops,id uuid,actor uuid,hash text,rows jsonb,approved uuid,created timestamptz DEFAULT now(),PRIMARY KEY(shop,id),UNIQUE(shop,actor,hash));
-- Hybrid migration 001, additive and safe to reapply to a development workspace.
ALTER TABLE stock.imports ADD COLUMN IF NOT EXISTS review jsonb NOT NULL DEFAULT '{}';
CREATE TABLE IF NOT EXISTS devices(shop uuid REFERENCES shops,id uuid,token text UNIQUE,uid uuid REFERENCES users,branch uuid,name text,active boolean DEFAULT true,expires timestamptz DEFAULT now()+interval '30 days',PRIMARY KEY(shop,id),FOREIGN KEY(shop,branch) REFERENCES branches);
CREATE TABLE IF NOT EXISTS memory(shop uuid REFERENCES shops,actor uuid,thread uuid,ids jsonb,updated timestamptz DEFAULT now(),PRIMARY KEY(shop,actor,thread));
CREATE TABLE IF NOT EXISTS category_feedback(shop uuid REFERENCES shops,label text,category text NOT NULL,PRIMARY KEY(shop,label));
CREATE TABLE IF NOT EXISTS sync_status(shop uuid, device uuid, seen timestamptz DEFAULT now(), cursor bigint, last_conflicts integer DEFAULT 0, PRIMARY KEY(shop, device), FOREIGN KEY(shop, device) REFERENCES devices);
CREATE TABLE IF NOT EXISTS sync_conflicts(
    shop uuid, device uuid, command uuid, digest text, kind text NOT NULL,
    reason text NOT NULL, seen timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(shop,device,command,digest), FOREIGN KEY(shop,device) REFERENCES devices
);
-- Counter authority is explicit. Revocation never silently restores a web writer.
CREATE TABLE IF NOT EXISTS counter_binding(
 shop uuid primary key, device uuid not null, branch uuid not null,
 foreign key(shop,device) references devices,foreign key(shop,branch) references branches
);
CREATE TABLE IF NOT EXISTS counter_requests(
 shop uuid, device uuid not null, actor uuid not null, command uuid, body jsonb not null,
 fingerprint text not null, created timestamptz not null default now(),
 position bigint generated always as identity,
 status text not null default 'waiting' check(status in ('waiting','executing','confirmed','rejected','cancelled')),
 reason text, primary key(shop,command),foreign key(shop,device) references devices
);
CREATE INDEX IF NOT EXISTS waiting_by_shop ON counter_requests(shop,position) WHERE status IN ('waiting','executing');
DO $$
DECLARE t text;
BEGIN
FOREACH t IN ARRAY ARRAY['branches','products','balances','events','imports','devices','memory','category_feedback','sync_status','sync_conflicts','counter_binding','counter_requests'] LOOP
 EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',t);
 EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',t);
 EXECUTE format('DROP POLICY IF EXISTS workspace ON %I',t);
 EXECUTE format('CREATE POLICY workspace ON %I USING (shop = nullif(current_setting(''stock.tenant'', true),'''')::uuid) WITH CHECK (shop = nullif(current_setting(''stock.tenant'',true),'''')::uuid)', t);
END LOOP;
END $$;
