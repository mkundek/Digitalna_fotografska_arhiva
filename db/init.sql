-- Digitalna fotografska arhiva – početne tablice
-- Pokreće se automatski SAMO pri prvom pokretanju baze (prazan volumen baza_podaci).

-- 1) POSLOVI: jedan paket fotografija koji je arhivist učitao
CREATE TABLE poslovi (
    id          SERIAL PRIMARY KEY,
    naziv       TEXT NOT NULL,
    stvoren     TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 2) FOTOGRAFIJE: jedna fotografija = jedan redak
CREATE TABLE fotografije (
    id                   SERIAL PRIMARY KEY,
    posao_id             INTEGER NOT NULL REFERENCES poslovi(id),
    naziv_datoteke       TEXT NOT NULL,
    putanja_originala    TEXT NOT NULL,
    putanja_slicice      TEXT,

    -- obrada
    status               TEXT NOT NULL DEFAULT 'ceka'
                         CHECK (status IN ('ceka', 'obradeno', 'neuspjelo')),
    broj_pokusaja        INTEGER NOT NULL DEFAULT 0,
    pogreska             TEXT,

    -- metapodaci (točka 5: skenirane fotografije često nemaju datum ni mjesto)
    datum_od             DATE,                -- približan datum = raspon od–do
    datum_do             DATE,
    tocnost_datuma       TEXT NOT NULL DEFAULT 'nepoznat'
                         CHECK (tocnost_datuma IN ('tocan', 'mjesec', 'godina', 'desetljece', 'nepoznat')),
    mjesto               TEXT,
    osobe                TEXT,
    opis                 TEXT,
    fotoaparat           TEXT,
    nedostaju_metapodaci BOOLEAN NOT NULL DEFAULT FALSE,

    azurirano            TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 3) NEOBJAVLJENI ZADACI – outbox (točka 2)
-- upisuje se u ISTOJ transakciji kao fotografija; pozadinska korutina ih šalje u RabbitMQ
CREATE TABLE neobjavljeni_zadaci (
    id           SERIAL PRIMARY KEY,
    foto_id      INTEGER NOT NULL REFERENCES fotografije(id),
    stvoren      TIMESTAMPTZ NOT NULL DEFAULT now(),
    objavljen    BOOLEAN NOT NULL DEFAULT FALSE,
    objavljen_u  TIMESTAMPTZ
);

-- indeksi za brže upite
CREATE INDEX idx_fotografije_posao_status ON fotografije (posao_id, status);
CREATE INDEX idx_outbox_neobjavljeni ON neobjavljeni_zadaci (id) WHERE objavljen = FALSE;

-- Napredak posla (točka 1) računa se PREBROJAVANJEM, ne zbrajanjem (+1):
--   SELECT count(*) FILTER (WHERE status = 'obradeno')  AS obradeno,
--          count(*) FILTER (WHERE status = 'neuspjelo') AS neuspjelo,
--          count(*)                                      AS ukupno
--   FROM fotografije WHERE posao_id = 1;
