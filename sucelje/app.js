// Web-sučelje (Vue 3, Composition API). Razgovara samo s API-pristupnikom.
const { createApp, ref, reactive, onMounted, onUnmounted } = Vue;
const API = window.KONFIG.API_URL;

createApp({
  setup() {
    // ---------- stanje sučelja ----------
    const token = ref(sessionStorage.getItem("token") || "");
    const unosTokena = ref("");
    const uloga = ref("");
    const kartica = ref("");
    const kartice = ref([]);
    const greska = ref("");
    const poruka = ref("");

    // ---------- pomoćna funkcija za pozive API-ja ----------
    async function api(putanja, opcije = {}) {
      const odgovor = await fetch(API + putanja, {
        ...opcije,
        headers: { Authorization: "Bearer " + token.value, ...(opcije.headers || {}) },
      });
      if (odgovor.status === 401) { odjava(); throw new Error("Prijava je istekla ili token nije ispravan."); }
      const podaci = await odgovor.json().catch(() => ({}));
      if (!odgovor.ok) {
        const d = podaci.detail;
        throw new Error(Array.isArray(d) ? d.map(x => x.msg).join("; ") : (d || "Pogreška " + odgovor.status));
      }
      return podaci;
    }
    const json = (metoda, tijelo) => ({
      method: metoda, body: JSON.stringify(tijelo), headers: { "Content-Type": "application/json" },
    });
    let satPoruke;
    function obavijesti(tekst) {
      poruka.value = tekst; greska.value = "";
      clearTimeout(satPoruke);                       // nova poruka poništi odbrojavanje stare
      satPoruke = setTimeout(() => (poruka.value = ""), 5000);
    }
    function pogreska(e) { greska.value = e.message; poruka.value = ""; }

    // ---------- prijava i odjava ----------
    async function prijava() {
      token.value = unosTokena.value.trim() || token.value;
      try {
        const ja = await api("/ja");
        uloga.value = ja.uloga;
        sessionStorage.setItem("token", token.value);
        kartice.value = ja.uloga === "arhivist"
          ? [{ id: "ucitavanje", naziv: "Učitavanje" }, { id: "poslovi", naziv: "Poslovi" }, { id: "pretraga", naziv: "Pretraga" }]
          : [{ id: "stanje", naziv: "Stanje" }, { id: "poslovi", naziv: "Poslovi" }];
        greska.value = "";
        otvori(kartice.value[0].id);
      } catch (e) { pogreska(e); }
    }
    function odjava() {
      sessionStorage.removeItem("token");
      token.value = ""; uloga.value = ""; unosTokena.value = "";
    }
    function otvori(id) {
      kartica.value = id; greska.value = "";
      if (id === "poslovi") osvjeziPoslove();
      if (id === "pretraga") pretrazi();
      if (id === "stanje") osvjeziStanje();
    }

    // ---------- učitavanje paketa ----------
    const naziv = ref("");
    const datoteke = ref([]);
    const saljem = ref(false);
    async function ucitaj() {
      const obrazac = new FormData();
      obrazac.append("naziv", naziv.value);
      datoteke.value.forEach(d => obrazac.append("datoteke", d));
      saljem.value = true;
      try {
        const posao = await api("/poslovi", { method: "POST", body: obrazac });
        obavijesti(`Paket „${posao.naziv}” učitan (${posao.broj_fotografija} fotografija). Obrada je pokrenuta.`);
        naziv.value = ""; datoteke.value = [];
        otvori("poslovi");
      } catch (e) { pogreska(e); } finally { saljem.value = false; }
    }

    // ---------- poslovi i napredak ----------
    const poslovi = ref([]);
    const napredak = reactive({});
    async function osvjeziPoslove() {
      try {
        poslovi.value = (await api("/poslovi")).reverse();   // najnoviji prvi
        // napredak svih poslova dohvaćamo ISTOVREMENO (konkurentno, kao asyncio.gather)
        const rezultati = await Promise.all(poslovi.value.map(p => api(`/poslovi/${p.id}/napredak`)));
        rezultati.forEach(n => (napredak[n.posao_id] = n));
      } catch (e) { pogreska(e); }
    }

    // ---------- skupni i ručni unos metapodataka (točka 5) ----------
    const noviMetapodaci = (samoPrazna = false) =>
      reactive({ tip: "", vrijednost: "", mjesto: "", osobe: "", opis: "", samo_prazna: samoPrazna });
    function tijeloMetapodataka(u) {
      const t = {};
      if (u.tip && u.vrijednost !== "") t[u.tip] = u.tip === "datum" ? u.vrijednost : Number(u.vrijednost);
      for (const polje of ["mjesto", "osobe", "opis"]) if (u[polje]?.trim()) t[polje] = u[polje].trim();
      return t;
    }
    const skupniPosao = ref(null);
    const skupni = ref(noviMetapodaci(true));
    async function spremiSkupno() {
      try {
        const r = await api(`/poslovi/${skupniPosao.value.id}/metapodaci`,
          json("PATCH", { ...tijeloMetapodataka(skupni.value), samo_prazna: skupni.value.samo_prazna }));
        obavijesti(`Ažurirano fotografija: ${r.azurirano_fotografija}.` +
          (skupni.value.samo_prazna ? " Podaci koje su fotografije već imale (npr. datum iz EXIF-a) nisu prepisani." : ""));
        skupniPosao.value = null;
      } catch (e) { pogreska(e); }
    }

    // ---------- pretraga ----------
    const filter = reactive({ godina: "", mjesto: "", tekst: "", nedostaju: false, posao_id: "" });
    const fotografije = ref([]);
    async function pretrazi() {
      const p = new URLSearchParams({ limit: 200 });
      if (filter.godina) p.set("godina", filter.godina);
      if (filter.mjesto) p.set("mjesto", filter.mjesto);
      if (filter.tekst) p.set("tekst", filter.tekst);
      if (filter.nedostaju) p.set("nedostaju_metapodaci", "true");
      if (filter.posao_id) p.set("posao_id", filter.posao_id);
      try { fotografije.value = await api("/fotografije?" + p); } catch (e) { pogreska(e); }
    }
    function ocistiFiltre() {
      Object.assign(filter, { godina: "", mjesto: "", tekst: "", nedostaju: false, posao_id: "" });
      pretrazi();
    }
    function pretraziPosao(id) {
      Object.assign(filter, { godina: "", mjesto: "", tekst: "", nedostaju: false, posao_id: id });
      if (uloga.value === "arhivist") otvori("pretraga");
    }
    const uredivanje = ref(null);
    const unos = ref(noviMetapodaci());
    function uredi(f) {
      uredivanje.value = f;
      unos.value = noviMetapodaci();
      Object.assign(unos.value, { mjesto: f.mjesto || "", osobe: f.osobe || "", opis: f.opis || "" });
    }
    async function spremiMetapodatke() {
      try {
        const nova = await api(`/fotografije/${uredivanje.value.id}/metapodaci`, json("PATCH", tijeloMetapodataka(unos.value)));
        fotografije.value = fotografije.value.map(f => (f.id === nova.id ? nova : f));
        uredivanje.value = null;
        obavijesti("Metapodaci su spremljeni.");
      } catch (e) { pogreska(e); }
    }
    function prikaziDatum(f) {
      if (!f.datum_od) return "datum nepoznat";
      const [g, m, d] = f.datum_od.split("-");
      return { tocan: `${d}.${m}.${g}.`, mjesec: `${m}/${g}`, godina: `${g}.`, desetljece: `${g}-e` }[f.tocnost_datuma] || g;
    }

    // ---------- operater ----------
    const stanje = ref(null);
    const neuspjele = ref([]);
    async function osvjeziStanje() {
      try {
        [stanje.value, neuspjele.value] = await Promise.all([
          api("/operater/stanje"), api("/fotografije?status=neuspjelo&limit=200"),
        ]);
      } catch (e) { pogreska(e); }
    }
    async function ponovnoPokreni() {
      try {
        const r = await api("/operater/ponovno-pokreni", { method: "POST" });
        obavijesti(`Ponovno pokrenuto: ${r.ponovno_pokrenuto} fotografija.`);
        osvjeziStanje();
      } catch (e) { pogreska(e); }
    }

    // ---------- automatsko osvježavanje svake 2 sekunde ----------
    let sat;
    onMounted(() => {
      if (token.value) prijava();
      sat = setInterval(() => {
        if (!uloga.value) return;
        if (kartica.value === "poslovi") osvjeziPoslove();
        if (kartica.value === "stanje") osvjeziStanje();
      }, 2000);
    });
    onUnmounted(() => clearInterval(sat));

    return {
      API, unosTokena, uloga, kartica, kartice, greska, poruka, prijava, odjava, otvori,
      naziv, datoteke, saljem, ucitaj,
      poslovi, napredak, skupniPosao, skupni, noviMetapodaci, spremiSkupno,
      filter, fotografije, pretrazi, pretraziPosao, ocistiFiltre, uredivanje, unos, uredi, spremiMetapodatke, prikaziDatum,
      stanje, neuspjele, ponovnoPokreni,
    };
  },
}).mount("#app");
