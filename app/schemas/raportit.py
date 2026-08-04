from pydantic import BaseModel
from typing import List, Optional, Any, Dict

class OriginData(BaseModel):
    alkuperatyyppi: Optional[str] = None
    maan_ISOkoodi: Optional[str] = None
    maa: Optional[str] = None
    alue: Optional[str] = None
    ala_alue: Optional[str] = None
    kunta: Optional[str] = None
    kyla: Optional[str] = None
    kasvupaikka: Optional[str] = None
    korkeus: Optional[str] = None
    grid_27_E: Optional[str] = None
    latitude: Optional[str] = None
    longitude: Optional[str] = None
    keraaja: Optional[str] = None
    kerayspvm: Optional[str] = None
    keraysnumero: Optional[str] = None
    keraysretki: Optional[str] = None
    muita_keraystietoja: Optional[str] = None

class InspectionData(BaseModel):
    date: Optional[str] = None
    living: Optional[str] = None
    notes: Optional[str] = None
    inspector: Optional[str] = None
    plant_notes: Optional[str] = None

class PlacementData(BaseModel):
    name: Optional[str] = None
    coordinates: Optional[str] = None
    status: Optional[str] = None
    date: Optional[str] = None
    notes: Optional[str] = None
    inspections: Optional[List[InspectionData]] = None

class DepartmentData(BaseModel):
    name: Optional[str] = None
    notes: Optional[str] = None
    placements: Optional[List[PlacementData]] = None

class DeterminationData(BaseModel):
    date: Optional[str] = None
    by: Optional[str] = None
    level: Optional[str] = None
    notes: Optional[str] = None
    old_taxon: Optional[str] = None
    new_taxon: Optional[str] = None

class SeedData(BaseModel):
    bank: Optional[str] = None
    left: Optional[str] = None
    storage_method: Optional[str] = None
    notes: Optional[str] = None

class ActionData(BaseModel):
    date: Optional[str] = None
    action: Optional[str] = None
    maker: Optional[str] = None
    notes: Optional[str] = None

class SampleData(BaseModel):
    type: Optional[str] = None
    location: Optional[str] = None

class ExtendedData(BaseModel):
    saapumispvm: Optional[str] = None
    millaisena_saatu: Optional[str] = None
    lisatiedot: Optional[str] = None
    lahettaja_nimi: Optional[str] = None
    lahettaja_tunnus: Optional[str] = None
    erikoiskokoelma: Optional[str] = None
    materiaalin_arvo: Optional[str] = None
    lisayshistoria: Optional[str] = None
    hankintahistoria: Optional[str] = None
    kasvin_huomautuksia: Optional[str] = None
    rauhoitus: Optional[str] = None
    sopimukset: Optional[List[str]] = None
    
    departments: Optional[List[DepartmentData]] = None
    origin: Optional[List[OriginData]] = None
    seeds: Optional[List[SeedData]] = None
    actions: Optional[List[ActionData]] = None
    cultivation_purposes: Optional[List[str]] = None
    samples: Optional[List[SampleData]] = None
    determinations: Optional[List[DeterminationData]] = None
    inspections: Optional[List[InspectionData]] = None

class ReportItemBase(BaseModel):
    hankintanumero: Optional[str] = None
    hankintanimi: Optional[str] = None
    tieteellinen_nimi: Optional[str] = None
    heimo: Optional[str] = None
    erikoiskokoelma: Optional[str] = None
    status: Optional[str] = None
    locations: Optional[List[Dict[str, str]]] = None
    extended_data: Optional[ExtendedData] = None

class ReportResponse(BaseModel):
    items: List[ReportItemBase]

class SqlQuery(BaseModel):
    query: str

class SqlReportResponse(BaseModel):
    columns: List[str]
    rows: List[List[Any]]

class SenderItem(BaseModel):
    nimi: Optional[str] = None
    tunnus: Optional[str] = None
    osoite: Optional[str] = None
    puhelin: Optional[str] = None
    lisatiedot: Optional[str] = None

class ReferenceItem(BaseModel):
    lyhenne: Optional[str] = None
    koko_viite: Optional[str] = None
    lisatiedot: Optional[str] = None

class SenderReferenceResponse(BaseModel):
    items: List[Any]

class TaxonReportItem(BaseModel):
    heimo: Optional[str] = None
    tieteellinen_nimi: Optional[str] = None
    suku: Optional[str] = None
    suvun_auktori: Optional[str] = None
    laji: Optional[str] = None
    lajin_auktori: Optional[str] = None
    muunkieliset_nimet: Optional[List[str]] = None
    synonyymit: Optional[List[str]] = None
    maailman_levinneisyysalueet: Optional[List[str]] = None
    suomalaiset_levinneisyysalueet: Optional[List[str]] = None
    alkuperaiset_kasvupaikat: Optional[List[str]] = None
    suomalaiset_kasvupaikat: Optional[List[str]] = None
    suunnitellut_kasvupaikat: Optional[List[Dict[str, str]]] = None
    ymparistoindikaattoriluonteet: Optional[List[str]] = None
    kayttotarkoitukset: Optional[List[str]] = None
    muita_tietoja: Optional[str] = None
    viljelytiedot: Optional[List[Dict[str, str]]] = None
    sopimukset: Optional[List[str]] = None
    naytetiedot: Optional[List[Dict[str, str]]] = None
    lapputiedot: Optional[List[str]] = None

class TaxonReportResponse(BaseModel):
    items: List[TaxonReportItem]

class ListHakuResponse(BaseModel):
    items: List[Dict[str, str]]
