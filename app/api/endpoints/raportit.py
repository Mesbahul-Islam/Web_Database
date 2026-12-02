import re
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session, joinedload, selectinload

from app.database import get_db
from app.security.utils import require_admin
from app.models.alkuperaa_koskevat_tiedot import AlkuperaaKoskevatTiedot
from app.models.alkuperainen_kasvupaikka import AlkuperainenKasvupaikka
from app.models.hankintatiedot import Hankintatiedot
from app.models.heimo import Heimo
from app.models.kansainvaliset_sopimukset import KansainvalisetSopimukset
from app.models.kasvatustietoja import Kasvatustietoja
from app.models.kasvin_kayttotarkoitus import KasvinKayttotarkoitus
from app.models.lahettaja import Lahettaja
from app.models.lista_haku import ListaHaku
from app.models.maailman_levinneisyysalue import MaailmanLevinneisyysalue
from app.models.maaritysmerkinta import Maaritysmerkinta
from app.models.muunkielinen_nimi import MuunkielinenNimi
from app.models.naytetieto import Naytetieto
from app.models.naytetietoja import Naytetietoja
from app.models.osastopaikka import Osastopaikka
from app.models.puutarhassa_viljelyn_tarkoitus import PuutarhassaViljelynTarkoitus
from app.models.sijoituspaikka import Sijoituspaikka
from app.models.suomalainen_kasvupaikka import SuomalainenKasvupaikka
from app.models.suomalainen_levinneisyysalue import SuomalainenLevinneisyysalue
from app.models.suunniteltu_kasvupaikka import SuunniteltuKasvupaikka
from app.models.synonyymi import Synonyymi
from app.models.taksoni import Taksoni
from app.models.taksonin_lappu import TaksoninLappu
from app.models.taksonin_viljelytiedot import TaksoninViljelytiedot
from app.models.tarkastusmerkinta import Tarkastusmerkinta
from app.models.toimenpide import Toimenpide
from app.models.viite import Viite
from app.models.ymparistoindikaattoriluonne import Ymparistoindikaattoriluonne
from app.schemas.raportit import (
    ExtendedData,
    ListHakuResponse,
    ReferenceItem,
    ReportItemBase,
    ReportResponse,
    SenderItem,
    SenderReferenceResponse,
    SqlQuery,
    SqlReportResponse,
    TaxonReportItem,
    TaxonReportResponse,
    OriginData,
    DepartmentData,
    PlacementData,
    InspectionData,
    SeedData,
    ActionData,
    SampleData,
    DeterminationData
)

router = APIRouter()

def _get_base_report_query(db: Session, eager_load_extended: bool = False, eager_load_departments: bool = False):
    query = db.query(Hankintatiedot).join(
        Taksoni, Hankintatiedot.taksonin_nro == Taksoni.taksonin_nro
    ).outerjoin(
        Heimo, Taksoni.jarjestysnumero == Heimo.jarjestysnumero
    )
    
    # Base loads
    query = query.options(
        joinedload(Hankintatiedot.taksoni).joinedload(Taksoni.heimo)
    )
    
    if eager_load_extended:
        query = query.options(
            joinedload(Hankintatiedot.lahettaja),
            joinedload(Hankintatiedot.taksoni).selectinload(Taksoni.taksonin_viljelytiedot),
            joinedload(Hankintatiedot.taksoni).selectinload(Taksoni.kansainvaliset_sopimukset),
            selectinload(Hankintatiedot.alkuperaa_koskevat_tiedot),
            selectinload(Hankintatiedot.kasvatustietoja),
            selectinload(Hankintatiedot.toimenpide),
            selectinload(Hankintatiedot.puutarhassa_viljelyn_tarkoitus),
            selectinload(Hankintatiedot.naytetietoja),
            selectinload(Hankintatiedot.maaritysmerkinta)
        )
        
    if eager_load_departments or eager_load_extended:
        query = query.options(
            selectinload(Hankintatiedot.osastopaikka).selectinload(Osastopaikka.sijoituspaikka).selectinload(Sijoituspaikka.tarkastusmerkinta)
        )
        
    return query

def _extract_extended_data(h: Hankintatiedot, extensiveData: bool, department: bool, originData: bool,
                           seedData: bool, actions: bool, cultivationPurpose: bool, sampleData: bool,
                           determinationMarks: bool, lastInspection: bool = False, allInspections: bool = False) -> Optional[ExtendedData]:
    if not any([extensiveData, department, originData, seedData, actions, cultivationPurpose, sampleData, determinationMarks]):
        return None
        
    ext = ExtendedData()
    has_data = False
    
    if extensiveData:
        ext.saapumispvm = getattr(h, 'saapumispvm', None)
        ext.millaisena_saatu = getattr(h, 'millaisena_saatu', None)
        ext.lisatiedot = getattr(h, 'lisatiedot', None)
        
        ext.lahettaja_tunnus = h.lahettaja.lahettajan_tunnus_puutarha if h.lahettaja else None
        ext.lahettaja_nimi = h.lahettaja.lahettajan_nimi if h.lahettaja else None
        
        ext.erikoiskokoelma = getattr(h, 'erikoiskokoelma_oma_puutarha', None)
        ext.materiaalin_arvo = getattr(h, 'materiaalin_arvo', None)
        ext.lisayshistoria = getattr(h, 'lisayshistoria', None)
        ext.hankintahistoria = getattr(h, 'hankintahistoria', None)
        ext.kasvin_huomautuksia = getattr(h, 'kasvin_huomautuksia', None)
        
        if h.taksoni:
            if h.taksoni.taksonin_viljelytiedot:
                ext.rauhoitus = h.taksoni.taksonin_viljelytiedot[0].rauhoitus if h.taksoni.taksonin_viljelytiedot[0].rauhoitus else None
            if h.taksoni.kansainvaliset_sopimukset:
                ext.sopimukset = [s.Sopimuksen_nimi for s in h.taksoni.kansainvaliset_sopimukset if s.Sopimuksen_nimi]
                
        if any([ext.saapumispvm, ext.millaisena_saatu, ext.lisatiedot, ext.lahettaja_tunnus, ext.lahettaja_nimi, ext.erikoiskokoelma, ext.materiaalin_arvo, ext.lisayshistoria, ext.hankintahistoria, ext.kasvin_huomautuksia, ext.rauhoitus, ext.sopimukset]):
            has_data = True
            
    if department and h.osastopaikka:
        ext.departments = []
        for d in h.osastopaikka:
            dept_data = DepartmentData(
                name=d.osaston_nimi,
                notes=d.kasvin_huomautuksia,
                placements=[]
            )
            for p in d.sijoituspaikka:
                place_data = PlacementData(
                    name=p.sijoituspaikan_nimi,
                    coordinates=p.sijoituspaikan_koordinaatit,
                    status=p.kasvin_status,
                    date=str(p.sijoituspvm) if p.sijoituspvm else None,
                    notes=p.kasvin_huomautuksia,
                    inspections=[]
                )
                if lastInspection or allInspections:
                    sorted_inspections = sorted(p.tarkastusmerkinta, key=lambda i: i.tarkastuspvm, reverse=True) if p.tarkastusmerkinta else []
                    if not allInspections and sorted_inspections:
                        sorted_inspections = [sorted_inspections[0]]
                        
                    for insp in sorted_inspections:
                        if not insp.deleted_at:
                            place_data.inspections.append(InspectionData(
                                date=str(insp.tarkastuspvm) if insp.tarkastuspvm else None,
                                living=str(insp.elavia_yksiloita) if insp.elavia_yksiloita else None,
                                notes=insp.menestymista_koskevat_havainnot,
                                inspector=insp.tarkastaja,
                                plant_notes=insp.kasvin_huomautuksia
                            ))
                dept_data.placements.append(place_data)
            ext.departments.append(dept_data)
        if ext.departments:
            has_data = True
            
    if originData and h.alkuperaa_koskevat_tiedot:
        ext.origin = []
        for o in h.alkuperaa_koskevat_tiedot:
            ext.origin.append(OriginData(
                alkuperatyyppi=o.alkuperatyyppi,
                maan_ISOkoodi=o.maan_ISOkoodi,
                maa=o.maa,
                alue=o.alue,
                ala_alue=o.ala_alue,
                kunta=o.kunta,
                kyla=o.kyla,
                kasvupaikka=o.kasvupaikka,
                korkeus=o.korkeus,
                grid_27_E=o.grid_27_E,
                latitude=o.latitude,
                longitude=o.longitude,
                keraaja=o.keraaja,
                kerayspvm=o.kerayspvm,
                keraysnumero=o.keraysnumero,
                keraysretki=o.keraysretki,
                muita_keraystietoja=o.muita_keraystietoja
            ))
        if ext.origin:
            has_data = True
            
    if seedData and h.kasvatustietoja:
        ext.seeds = []
        for s in h.kasvatustietoja:
            ext.seeds.append(SeedData(
                bank=s.siemenpankki,
                left=str(s.siemenia_jaljella) if s.siemenia_jaljella else None,
                storage_method=s.siementen_varastoimistapa,
                notes=s.huomautuksia
            ))
        if ext.seeds:
            has_data = True
            
    if actions and h.toimenpide:
        ext.actions = []
        for a in h.toimenpide:
            if not a.deleted_at:
                ext.actions.append(ActionData(
                    date=str(a.pvm) if a.pvm else None,
                    action=str(a.toimenpide) if a.toimenpide else None,
                    maker=None,
                    notes=None
                ))
        if ext.actions:
            has_data = True
            
    if cultivationPurpose and h.puutarhassa_viljelyn_tarkoitus:
        ext.cultivation_purposes = [cp.puutarhassa_viljelyn_tarkoitus for cp in h.puutarhassa_viljelyn_tarkoitus if cp.puutarhassa_viljelyn_tarkoitus]
        has_data = True
        
    if sampleData and h.naytetietoja:
        ext.samples = []
        for s in h.naytetietoja:
            ext.samples.append(SampleData(
                type=str(s.naytteen_tyyppi) if s.naytteen_tyyppi else None,
                location=str(s.naytteen_sijainti) if s.naytteen_sijainti else None
            ))
        if ext.samples:
            has_data = True
            
    if determinationMarks and h.maaritysmerkinta:
        ext.determinations = []
        for dm in h.maaritysmerkinta:
            ext.determinations.append(DeterminationData(
                date=str(dm.maarityspvm) if dm.maarityspvm else None,
                by=str(dm.maarittaja) if dm.maarittaja else None,
                level=dm.maaritystaso,
                notes=dm.huomautus,
                old_taxon=dm.vanhataksoni,
                new_taxon=str(dm.uusitaksoni) if dm.uusitaksoni else None
            ))
        if ext.determinations:
            has_data = True
            
    return ext if has_data else None


@router.get("/hankinta", response_model=ReportResponse)
def generate_hankinta_raportti(
    taxon: Optional[str] = None,
    acquisition_number: Optional[str] = None,
    extensiveData: bool = False,
    department: bool = False,
    lastInspection: bool = False,
    allInspections: bool = False,
    determinationMarks: bool = False,
    seedData: bool = False,
    actions: bool = False,
    cultivationPurpose: bool = False,
    sampleData: bool = False,
    originData: bool = False,
    db: Session = Depends(get_db)
):
    eager_load_extended = any([extensiveData, department, originData, seedData, actions, cultivationPurpose, sampleData, determinationMarks])
    query = _get_base_report_query(db, eager_load_extended)
    
    if taxon:
        query = query.filter(Taksoni.tieteellinen_nimi.ilike(f"%{taxon}%"))
    if acquisition_number:
        query = query.filter(Hankintatiedot.hankintanumero.ilike(f"%{acquisition_number}%"))
        
    query = query.order_by(Heimo.nimi, Taksoni.tieteellinen_nimi, Hankintatiedot.hankintanumero)
    rows = query.all()
    
    items = []
    for h in rows:
        ext_data = _extract_extended_data(h, extensiveData, department, originData, seedData, actions, cultivationPurpose, sampleData, determinationMarks, lastInspection, allInspections)

        t = h.taksoni
        heimo = t.heimo if t else None
        
        items.append(ReportItemBase(
            hankintanumero=h.hankintanumero,
            hankintanimi=h.hankintanimi,
            tieteellinen_nimi=t.tieteellinen_nimi if t else None,
            heimo=heimo.nimi if heimo else "Tuntematon heimo",
            extended_data=ext_data
        ))
        
    return {"items": items}

@router.get("/kokooma", response_model=ReportResponse)
def generate_kokooma_raportti(
    taxon: Optional[str] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = _get_base_report_query(db, eager_load_departments=True)
    if taxon:
        query = query.filter(Taksoni.tieteellinen_nimi.ilike(f"%{taxon}%"))
        
    query = query.order_by(Heimo.nimi, Taksoni.tieteellinen_nimi, Hankintatiedot.hankintanumero)
    rows = query.all()
    
    items = []
    for h in rows:
        t = h.taksoni
        heimo = t.heimo if t else None
        
        sijs = []
        for o in h.osastopaikka:
            for s in o.sijoituspaikka:
                if status and status != "Any" and s.kasvin_status != status:
                    continue
                sijs.append(s)
            
        if status and status != "Any" and not sijs:
            continue
            
        locations = [{"location": s.sijoituspaikan_nimi, "status": s.kasvin_status} for s in sijs if s.sijoituspaikan_nimi]
        
        items.append(ReportItemBase(
            hankintanumero=h.hankintanumero,
            tieteellinen_nimi=t.tieteellinen_nimi if t else None,
            heimo=heimo.nimi if heimo else "Tuntematon heimo",
            locations=locations
        ))
            
    return {"items": items}

@router.get("/erikois", response_model=ReportResponse)
def generate_erikois_raportti(
    collection_name: Optional[str] = None,
    extensiveData: bool = False,
    department: bool = False,
    originData: bool = False,
    lastInspection: bool = False,
    allInspections: bool = False,
    seedData: bool = False,
    determinationMarks: bool = False,
    sampleData: bool = False,
    actions: bool = False,
    cultivationPurpose: bool = False,
    db: Session = Depends(get_db)
):
    eager_load_extended = any([extensiveData, department, originData, seedData, actions, cultivationPurpose, sampleData, determinationMarks])
    query = _get_base_report_query(db, eager_load_extended)
    query = query.filter(
        Hankintatiedot.erikoiskokoelma_oma_puutarha != None,
        Hankintatiedot.erikoiskokoelma_oma_puutarha != ''
    )
    
    if collection_name and collection_name != "Any":
        query = query.filter(Hankintatiedot.erikoiskokoelma_oma_puutarha.ilike(f"%{collection_name}%"))
        
    query = query.order_by(Heimo.nimi, Taksoni.tieteellinen_nimi, Hankintatiedot.hankintanumero)
    rows = query.all()
    
    sorted_rows = sorted(rows, key=lambda x: x.erikoiskokoelma_oma_puutarha or "")
    
    items = []
    for h in sorted_rows:
        ext_data = _extract_extended_data(h, extensiveData, department, originData, seedData, actions, cultivationPurpose, sampleData, determinationMarks, lastInspection, allInspections)
        
        t = h.taksoni
        heimo = t.heimo if t else None
        
        items.append(ReportItemBase(
            hankintanumero=h.hankintanumero,
            tieteellinen_nimi=t.tieteellinen_nimi if t else None,
            heimo=heimo.nimi if heimo else "Tuntematon heimo",
            erikoiskokoelma=h.erikoiskokoelma_oma_puutarha,
            extended_data=ext_data
        ))
                
    return {"items": items}

@router.get("/suppea_osasto", response_model=ReportResponse)
def generate_suppea_osasto_raportti(
    department: Optional[str] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = db.query(Osastopaikka, Hankintatiedot, Taksoni).join(
        Hankintatiedot, Osastopaikka.hankintaID == Hankintatiedot.hankintaID
    ).join(
        Taksoni, Hankintatiedot.taksonin_nro == Taksoni.taksonin_nro
    )
    if department:
        query = query.filter(Osastopaikka.osaston_nimi.ilike(f"%{department}%"))
    rows = query.all()
    
    items = []
    for o, h, t in rows:
        items.append(ReportItemBase(
            hankintanumero=h.hankintanumero,
            tieteellinen_nimi=t.tieteellinen_nimi,
            locations=[{"department": o.osaston_nimi}]
        ))
    return {"items": items}

@router.get("/laaja_osasto")
def generate_laaja_osasto_raportti(
    department_filter: Optional[str] = Query(None, alias="department_filter"),
    taxon: Optional[str] = None,
    acquisition_number: Optional[str] = None,
    status: Optional[str] = None,
    family: Optional[str] = None,
    onlyDepartmentNames: bool = False,
    sortBy: Optional[str] = None,
    extensiveData: bool = False,
    originData: bool = False,
    determinationMarks: bool = False,
    seedData: bool = False,
    actions: bool = False,
    cultivationPurpose: bool = False,
    sampleData: bool = False,
    department: bool = False,
    lastInspection: bool = False,
    allInspections: bool = False,
    db: Session = Depends(get_db)
):
    query = db.query(Osastopaikka, Hankintatiedot, Taksoni, Heimo).join(
        Hankintatiedot, Osastopaikka.hankintaID == Hankintatiedot.hankintaID
    ).join(
        Taksoni, Hankintatiedot.taksonin_nro == Taksoni.taksonin_nro
    ).outerjoin(
        Heimo, Taksoni.jarjestysnumero == Heimo.jarjestysnumero
    )

    if status and status != "Any":
        query = query.join(Sijoituspaikka, Osastopaikka.osaston_numero == Sijoituspaikka.osaston_numero)
        query = query.filter(Sijoituspaikka.kasvin_status == status)

    if department_filter:
        query = query.filter(Osastopaikka.osaston_nimi.ilike(f"%{department_filter}%"))
    if taxon:
        query = query.filter(Taksoni.tieteellinen_nimi.ilike(f"%{taxon}%"))
    if acquisition_number:
        query = query.filter(Hankintatiedot.hankintanumero.ilike(f"%{acquisition_number}%"))
    if family and family != "Any":
        query = query.filter(Heimo.nimi.ilike(f"%{family}%"))

    if sortBy == "scientific_name":
        query = query.order_by(Taksoni.tieteellinen_nimi)
    elif sortBy == "acquisition_number":
        query = query.order_by(Hankintatiedot.hankintanumero)
    elif sortBy == "family":
        query = query.order_by(Heimo.nimi, Taksoni.tieteellinen_nimi)

    query = query.distinct()
    rows = query.all()
    
    if onlyDepartmentNames:
        departments = sorted(list(set([row[0].osaston_nimi for row in rows if row[0].osaston_nimi])))
        return {"items": [{"name": d} for d in departments]}
        
    items = []
    hankinta_ids = [h.hankintaID for _, h, _, _ in rows]
    if hankinta_ids:
        eager_load_extended = any([extensiveData, department, originData, seedData, actions, cultivationPurpose, sampleData, determinationMarks])
        h_query = _get_base_report_query(db, eager_load_extended).filter(Hankintatiedot.hankintaID.in_(hankinta_ids))
        h_dict = {h.hankintaID: h for h in h_query.all()}
        
        for o, h, t, heimo in rows:
            loaded_h = h_dict.get(h.hankintaID, h)
            ext_data = _extract_extended_data(loaded_h, extensiveData, department, originData, seedData, actions, cultivationPurpose, sampleData, determinationMarks, lastInspection, allInspections)
            
            items.append({
                "department": o.osaston_nimi,
                "hankintanumero": loaded_h.hankintanumero,
                "tieteellinen_nimi": t.tieteellinen_nimi,
                "heimo": heimo.nimi if heimo else "Tuntematon heimo",
                "extended_data": ext_data.model_dump() if ext_data else None
            })
            
    return {"items": items}

@router.get("/lahettaja", response_model=ReportResponse)
def generate_lahettaja_raportti(
    sender: Optional[str] = None,
    senderId: Optional[str] = None,
    extensiveData: bool = False,
    department: bool = False,
    originData: bool = False,
    lastInspection: bool = False,
    allInspections: bool = False,
    seedData: bool = False,
    determinationMarks: bool = False,
    sampleData: bool = False,
    actions: bool = False,
    cultivationPurpose: bool = False,
    db: Session = Depends(get_db)
):
    eager_load_extended = any([extensiveData, department, originData, seedData, actions, cultivationPurpose, sampleData, determinationMarks])
    query = _get_base_report_query(db, eager_load_extended)
    
    if senderId:
        query = query.filter(Hankintatiedot.lahettajanro == senderId)
    
    rows = query.limit(500).all()
    
    items = []
    for h in rows:
        ext_data = _extract_extended_data(h, extensiveData, department, originData, seedData, actions, cultivationPurpose, sampleData, determinationMarks, lastInspection, allInspections)
        t = h.taksoni
        heimo = t.heimo if t else None
        
        items.append(ReportItemBase(
            hankintanumero=h.hankintanumero,
            tieteellinen_nimi=t.tieteellinen_nimi if t else None,
            heimo=heimo.nimi if heimo else "Tuntematon heimo",
            extended_data=ext_data
        ))
    return {"items": items}

@router.get("/lappu")
def generate_lappu_raportti(
    taxon: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = db.query(Taksoni)
    if taxon:
        query = query.filter(Taksoni.tieteellinen_nimi.ilike(f"%{taxon}%"))
    rows = query.limit(50).all()
    
    items = [{"tieteellinen_nimi": t.tieteellinen_nimi} for t in rows]
    return {"items": items}

@router.get("/siemen", response_model=ReportResponse)
def generate_siemen_raportti(
    taxon: Optional[str] = None,
    acquisition_number: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = db.query(Kasvatustietoja, Hankintatiedot, Taksoni).join(
        Hankintatiedot, Kasvatustietoja.hankintaID == Hankintatiedot.hankintaID
    ).join(
        Taksoni, Hankintatiedot.taksonin_nro == Taksoni.taksonin_nro
    ).filter(Kasvatustietoja.siemenia_jaljella == 'true')
    
    if taxon:
        query = query.filter(Taksoni.tieteellinen_nimi.ilike(f"%{taxon}%"))
    if acquisition_number:
        query = query.filter(Hankintatiedot.hankintanumero.ilike(f"%{acquisition_number}%"))
        
    rows = query.all()
    
    items = []
    for k, h, t in rows:
        items.append(ReportItemBase(
            hankintanumero=h.hankintanumero,
            tieteellinen_nimi=t.tieteellinen_nimi,
            extended_data=ExtendedData(seeds=[SeedData(bank=k.siemenpankki)])
        ))
    return {"items": items}

@router.get("/osasto_listaus", response_model=ReportResponse)
def generate_osasto_listaus_raportti(
    department: Optional[str] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = db.query(Osastopaikka, Hankintatiedot, Taksoni, Heimo).join(
        Hankintatiedot, Osastopaikka.hankintaID == Hankintatiedot.hankintaID
    ).join(
        Taksoni, Hankintatiedot.taksonin_nro == Taksoni.taksonin_nro
    ).outerjoin(
        Heimo, Taksoni.jarjestysnumero == Heimo.jarjestysnumero
    )

    if status and status != "Any":
        query = query.join(Sijoituspaikka, Osastopaikka.osaston_numero == Sijoituspaikka.osaston_numero)
        query = query.filter(Sijoituspaikka.kasvin_status == status)

    if department:
        query = query.filter(Osastopaikka.osaston_nimi.ilike(f"%{department}%"))

    query = query.order_by(Heimo.nimi, Taksoni.tieteellinen_nimi)
    rows = query.distinct().all()

    items = []
    osasto_numeros = [o.osaston_numero for o, _, _, _ in rows if o.osaston_numero]
    sijs_dict = {}
    if osasto_numeros:
        all_sijs = db.query(Sijoituspaikka).filter(Sijoituspaikka.osaston_numero.in_(osasto_numeros)).all()
        for s in all_sijs:
            if s.osaston_numero not in sijs_dict:
                sijs_dict[s.osaston_numero] = []
            sijs_dict[s.osaston_numero].append(s.sijoituspaikan_nimi)
            
    for o, h, t, heimo in rows:
        locations = [{"department": o.osaston_nimi}]
        if o.osaston_numero in sijs_dict:
            locations.append({"placement": ", ".join([name for name in sijs_dict[o.osaston_numero] if name])})
            
        items.append(ReportItemBase(
            hankintanumero=h.hankintanumero,
            tieteellinen_nimi=t.tieteellinen_nimi,
            heimo=heimo.nimi if heimo else "Tuntematon heimo",
            locations=locations
        ))
        
    return {"items": items}

@router.get("/lahettaja_viite")
def generate_lahettaja_viite_raportti(
    list_type: str = Query("sender", pattern="^(sender|reference)$"),
    extensiveData: bool = False,
    db: Session = Depends(get_db)
):
    if list_type == "sender":
        rows = db.query(Lahettaja).order_by(Lahettaja.lahettajan_nimi).limit(500).all()
        items = []
        for r in rows:
            item = {"nimi": r.lahettajan_nimi, "tunnus": r.lahettajan_tunnus_puutarha}
            if extensiveData:
                item["osoite"] = r.osoite
                item["puhelin"] = r.puhelin
                item["lisatiedot"] = r.lisatiedot
            items.append(item)
        return {"items": items}
        
    elif list_type == "reference":
        rows = db.query(Viite).order_by(Viite.viitteen_lyhenne).limit(500).all()
        items = []
        for r in rows:
            item = {"lyhenne": r.viitteen_lyhenne, "koko_viite": r.koko_viite}
            if extensiveData:
                item["lisatiedot"] = r.lisatiedot
            items.append(item)
        return {"items": items}

@router.get("/lista_haku", response_model=ListHakuResponse)
def get_prebuilt_queries(db: Session = Depends(get_db)):
    rows = db.query(ListaHaku).all()
    return {"items": [{"nimi": r.nimi} for r in rows if r.nimi]}

@router.get("/taksoni", response_model=TaxonReportResponse)
def generate_taksoni_raportti(
    taxon: Optional[str] = None,
    authorInfo: bool = False,
    foreignNames: bool = False,
    synonyms: bool = False,
    distributionData: bool = False,
    habitatData: bool = False,
    plannedHabitat: bool = False,
    environmentIndicator: bool = False,
    usagePurpose: bool = False,
    plantProperties: bool = False,
    cultivationData: bool = False,
    agreements: bool = False,
    sampleData: bool = False,
    labelData: bool = False,
    db: Session = Depends(get_db)
):
    query = db.query(Taksoni).outerjoin(
        Heimo, Taksoni.jarjestysnumero == Heimo.jarjestysnumero
    )
    query = query.options(joinedload(Taksoni.heimo))
    
    if foreignNames: query = query.options(selectinload(Taksoni.muunkielinen_nimi))
    if synonyms: 
        query = query.options(selectinload(Taksoni.synonyymi))
    if distributionData: 
        query = query.options(selectinload(Taksoni.maailman_levinneisyysalue), selectinload(Taksoni.suomalainen_levinneisyysalue))
    if habitatData:
        query = query.options(selectinload(Taksoni.alkuperainen_kasvupaikka), selectinload(Taksoni.suomalainen_kasvupaikka))
    if plannedHabitat: query = query.options(selectinload(Taksoni.suunniteltu_kasvupaikka))
    if environmentIndicator: query = query.options(selectinload(Taksoni.ymparistoindikaattoriluonne))
    if usagePurpose: query = query.options(selectinload(Taksoni.kasvin_kayttotarkoitus))
    if cultivationData: query = query.options(selectinload(Taksoni.taksonin_viljelytiedot))
    if agreements: query = query.options(selectinload(Taksoni.kansainvaliset_sopimukset))
    if sampleData: query = query.options(selectinload(Taksoni.naytetieto))
    if labelData: query = query.options(selectinload(Taksoni.taksonin_lappu))

    if taxon:
        query = query.filter(Taksoni.tieteellinen_nimi.ilike(f"%{taxon}%"))
    
    rows = query.all()
    items = []
    
    for t in rows:
        h = t.heimo
        item = TaxonReportItem(
            heimo=h.nimi if h else "Tuntematon heimo",
            tieteellinen_nimi=t.tieteellinen_nimi
        )
        
        if authorInfo:
            item.suku = t.suku
            item.suvun_auktori = t.suvun_auktori
            item.laji = t.laji
            item.lajin_auktori = t.lajin_auktori
            
        if foreignNames and t.muunkielinen_nimi:
            item.muunkieliset_nimet = [f.nimi for f in t.muunkielinen_nimi if f.nimi]
            
        if synonyms and t.synonyymi:
            item.synonyymit = [s.nimi for s in t.synonyymi if s.nimi]
            
        if distributionData:
            if t.maailman_levinneisyysalue:
                item.maailman_levinneisyysalueet = [m.levinneisyysalue for m in t.maailman_levinneisyysalue if m.levinneisyysalue]
            if t.suomalainen_levinneisyysalue:
                item.suomalaiset_levinneisyysalueet = [m.levinneisyysalue for m in t.suomalainen_levinneisyysalue if m.levinneisyysalue]
                
        if habitatData:
            if t.alkuperainen_kasvupaikka:
                item.alkuperaiset_kasvupaikat = [m.alkuperainen_kasvupaikka for m in t.alkuperainen_kasvupaikka if m.alkuperainen_kasvupaikka]
            if t.suomalainen_kasvupaikka:
                item.suomalaiset_kasvupaikat = [m.kasvupaikka for m in t.suomalainen_kasvupaikka if m.kasvupaikka]
                
        if plannedHabitat and t.suunniteltu_kasvupaikka:
            item.suunnitellut_kasvupaikat = [{"osasto": str(p.osasto), "sijoituspaikka": str(p.sijoituspaikka)} for p in t.suunniteltu_kasvupaikka]
            
        if environmentIndicator and t.ymparistoindikaattoriluonne:
            item.ymparistoindikaattoriluonteet = [e.ymparistoindikaattoriluonne for e in t.ymparistoindikaattoriluonne if e.ymparistoindikaattoriluonne]
            
        if usagePurpose and t.kasvin_kayttotarkoitus:
            item.kayttotarkoitukset = [u.kaytto for u in t.kasvin_kayttotarkoitus if u.kaytto]
            
        if plantProperties:
            item.muita_tietoja = t.muita_tietoja
            
        if cultivationData and t.taksonin_viljelytiedot:
            item.viljelytiedot = [{"kasvitaudit": c.kasvitaudit_ja_tuholaiset or "", "lisaystapa": c.lisaystapa or ""} for c in t.taksonin_viljelytiedot]
            
        if agreements and t.kansainvaliset_sopimukset:
            item.sopimukset = [a.Sopimuksen_nimi for a in t.kansainvaliset_sopimukset if a.Sopimuksen_nimi]
            
        if sampleData and t.naytetieto:
            item.naytetiedot = [{"tyyppi": str(n.tyyppi), "tiedot": str(n.tiedot)} for n in t.naytetieto]
            
        if labelData and t.taksonin_lappu:
            item.lapputiedot = [l.Lappu_teksti for l in t.taksonin_lappu if l.Lappu_teksti]
            
        items.append(item)
        
    return {"items": items}

SQL_REPORT_MAX_ROWS = 5000
_SQL_START = re.compile(r"^\s*(select|with)\b", re.IGNORECASE)
_SQL_FORBIDDEN_TABLES = re.compile(r"\busers\b", re.IGNORECASE)


def _validate_sql_report_query(raw: str) -> str:
    """Allow exactly one read-only SELECT/WITH statement, with no comments.

    The database session is also switched to read-only below; these checks
    stop statement stacking ("...; COMMIT; DROP ...") and comment tricks
    before anything reaches the database.
    """
    sql = raw.strip().rstrip(";").strip()
    if not sql:
        raise HTTPException(status_code=400, detail="Query is empty")
    if ";" in sql:
        raise HTTPException(status_code=400, detail="Only one statement is allowed")
    if "--" in sql or "/*" in sql:
        raise HTTPException(status_code=400, detail="Comments are not allowed")
    if not _SQL_START.match(sql):
        raise HTTPException(status_code=400, detail="Only SELECT queries are allowed")
    if _SQL_FORBIDDEN_TABLES.search(sql):
        raise HTTPException(status_code=400, detail="The users table cannot be queried")
    return sql


@router.post("/sql", response_model=SqlReportResponse, dependencies=[Depends(require_admin)])
def generate_sql_report(query: SqlQuery, db: Session = Depends(get_db)):
    sql = _validate_sql_report_query(query.query)
    dialect = db.get_bind().dialect.name
    try:
        if dialect == "sqlite":
            db.execute(text("PRAGMA query_only = ON"))
        else:
            db.execute(text("SET TRANSACTION READ ONLY"))

        result = db.execute(text(sql))
        rows = result.fetchmany(SQL_REPORT_MAX_ROWS)

        if not rows:
            return {"columns": [], "rows": []}

        cols = list(result.keys())
        formatted_rows = [list(row) for row in rows]

        return {"columns": cols, "rows": formatted_rows}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Query failed: {type(e).__name__}")
    finally:
        db.rollback()
        if dialect == "sqlite":
            db.execute(text("PRAGMA query_only = OFF"))
