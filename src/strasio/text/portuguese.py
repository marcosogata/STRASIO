"""Portuguese names for what the reports hold.

The code is in English and the program speaks Portuguese. A text without a
translation is shown in English instead of being hidden, because it may be a
warning. The tests make sure that this does not happen.
"""

from enum import Enum

from strasio.codes.nbr7190.moisture import MoistureClass
from strasio.codes.nbr7190.stability import EndConditions
from strasio.codes.nbr8681 import PermanentType, VariableType
from strasio.core.beam import Supports
from strasio.core.duration import LoadDuration
from strasio.core.report import Check, Step
from strasio.quick_check.timber import SELF_WEIGHT
from strasio.text.units import number

_CHECKS = {
    "bearing": "Compressão no apoio",
    "bending": "Flexão",
    "bending and compression": "Flexocompressão",
    "bending and tension": "Flexotração",
    "buckling": "Flambagem",
    "compression": "Compressão",
    "deflection from variable actions": "Flecha das cargas variáveis",
    "final deflection": "Flecha final",
    "instantaneous deflection": "Flecha instantânea",
    "lateral stability": "Estabilidade lateral",
    "maximum length": "Comprimento máximo",
    "minimum area": "Área mínima",
    "minimum thickness": "Largura mínima",
    "net final deflection": "Flecha final líquida",
    "shear": "Cisalhamento",
    "slenderness": "Esbeltez",
    "tension": "Tração",
    "torsion": "Torção",
}

_OMISSIONS = {
    "accidental bow above L/300 (6.5.2)": "Curvatura acidental acima de L/300 (6.5.2)",
    "anchorage of the supports against uplift": "Ancoragem dos apoios contra o arrancamento",
    "bearing on the supports": "Compressão nos apoios",
    "connection at the fixed end, which must resist the moment without rotating": (
        "Ligação do engaste, que precisa resistir ao momento sem girar"
    ),
    "connections": "Ligações",
    "deflection limit for beams connected to brittle finishes (8.2)": (
        "Limite de flecha para vigas ligadas a materiais frágeis (8.2)"
    ),
    "deflections and vibration": "Flechas e vibração",
    "fire": "Incêndio",
    "grain inclined more than 6 degrees": "Fibras inclinadas mais de 6°",
    "holes, except the net area given for axial forces": (
        "Furos, exceto a área líquida informada para a força normal"
    ),
    "larger reaction at the simple support if the fixed end rotates": (
        "Reação maior no apoio simples, se o engaste girar"
    ),
    "lateral stability of a section that is not rectangular (6.5.7)": (
        "Estabilidade lateral de seção não retangular (6.5.7)"
    ),
    "lateral stability, because the free end may rotate about the beam axis (6.5.6)": (
        "Estabilidade lateral: a ponta livre pode girar em torno do eixo da viga (6.5.6)"
    ),
    "lateral supports of both edges, needed because the moment changes sign": (
        "Travamento lateral das duas bordas, necessário porque o momento muda de sinal"
    ),
    "moments from known eccentricity, design curvature and imposed deformations (6.5.5), "
    "unless included in the given moments": (
        "Momentos de excentricidade conhecida, curvatura de projeto e deformações impostas "
        "(6.5.5), se não incluídos nos momentos informados"
    ),
    "notches": "Entalhes",
    "other sections: the forces of all actions must come from the same section": (
        "Outras seções: os esforços de todas as ações precisam ser da mesma seção"
    ),
    "rotation of the beam prevented at the supports (6.5.6)": (
        "Rotação da viga impedida nos apoios (6.5.6)"
    ),
    "self-weight, unless included in the given forces": (
        "Peso próprio, se não incluído nos esforços informados"
    ),
    "shear in two directions or torsion acting together": (
        "Cortante em duas direções ou torção atuando juntos"
    ),
    "vibration of floors": "Vibração de pisos",
}

_STEPS = {
    "absolute limit": "Limite absoluto",
    "area": "Área",
    "auxiliary factor": "Fator auxiliar",
    "bearing factor": "Fator da área de apoio",
    "bearing length": "Comprimento do apoio",
    "bearing stress": "Tensão no apoio",
    "bending flexibility": "Flexibilidade à flexão",
    "bending stress": "Tensão de flexão",
    "biaxial bending factor": "Fator da flexão oblíqua",
    "buckling factor": "Fator de flambagem",
    "buckling length": "Comprimento de flambagem",
    "camber": "Contraflecha",
    "characteristic axial force": "Força normal característica",
    "characteristic bending strength": "Resistência característica à flexão",
    "characteristic compressive strength": "Resistência característica à compressão",
    "characteristic load": "Carga característica",
    "characteristic moment": "Momento característico",
    "characteristic shear force along x": "Cortante característico em x",
    "characteristic shear force along y": "Cortante característico em y",
    "characteristic shear strength": "Resistência característica ao cisalhamento",
    "characteristic strength perpendicular to the grain": (
        "Resistência característica normal às fibras"
    ),
    "characteristic tensile strength": "Resistência característica à tração",
    "characteristic torque": "Momento de torção característico",
    "compressive stress": "Tensão de compressão",
    "creep factor": "Fator de fluência",
    "deflection from bending": "Parcela da flexão",
    "deflection from shear": "Parcela do cortante",
    "deflection from variable actions": "Flecha das cargas variáveis",
    "deflection limit": "Limite da flecha",
    "design axial force": "Força normal de cálculo",
    "design bending strength": "Resistência de cálculo à flexão",
    "design compressive strength": "Resistência de cálculo à compressão",
    "design load": "Carga de cálculo",
    "design moment": "Momento de cálculo",
    "design shear force along x": "Cortante de cálculo em x",
    "design shear force along y": "Cortante de cálculo em y",
    "design shear strength": "Resistência de cálculo ao cisalhamento",
    "design strength perpendicular to the grain": "Resistência de cálculo normal às fibras",
    "design tensile strength": "Resistência de cálculo à tração",
    "design torque": "Momento de torção de cálculo",
    "diameter": "Diâmetro",
    "distance between lateral supports": "Distância entre travas laterais",
    "distance over width": "Distância sobre largura",
    "effective modulus of elasticity": "Módulo de elasticidade efetivo",
    "elastic deflection": "Flecha elástica",
    "fifth percentile of the modulus of elasticity": "Módulo de elasticidade característico",
    "final deflection": "Flecha final",
    "first equation": "Primeira equação",
    "gravity": "Gravidade",
    "height": "Altura",
    "instantaneous deflection": "Flecha instantânea",
    "largest compressive stress": "Maior tensão de compressão",
    "largest distance over width": "Limite de distância sobre largura",
    "largest length over side": "Limite de comprimento sobre lado",
    "largest slenderness": "Esbeltez limite",
    "lateral stability factor": "Fator de estabilidade lateral",
    "length over side": "Comprimento sobre lado",
    "load duration factor": "Fator de duração da carga",
    "load of the quasi-permanent combination": "Carga da combinação quase permanente",
    "load of the rare combination": "Carga da combinação rara",
    "load of the variable actions": "Carga das ações variáveis",
    "mean density": "Densidade média",
    "minimum area": "Área mínima",
    "minimum thickness": "Largura mínima",
    "modification factor": "Fator de modificação",
    "modulus of elasticity": "Módulo de elasticidade",
    "moisture factor": "Fator de umidade",
    "net area": "Área líquida",
    "net final deflection": "Flecha final líquida",
    "partial factor": "Coeficiente de ponderação",
    "position of the largest deflection, from the fixed end, over the span": (
        "Posição da maior flecha, a partir do engaste, sobre o vão"
    ),
    "radius of gyration": "Raio de giração",
    "reaction at the simple support": "Reação no apoio simples",
    "relative slenderness": "Esbeltez relativa",
    "second equation": "Segunda equação",
    "second moment of area": "Momento de inércia",
    "section modulus": "Módulo resistente",
    "shear deformation factor": "Fator de forma do cortante",
    "shear flexibility": "Flexibilidade ao cortante",
    "shear modulus": "Módulo de elasticidade transversal",
    "shear stress": "Tensão de cisalhamento",
    "shear stress factor": "Fator de tensão de cisalhamento",
    "slenderness": "Esbeltez",
    "span": "Vão",
    "straightness factor": "Fator de alinhamento",
    "stress limit for lateral stability": "Tensão limite da estabilidade lateral",
    "tensile stress": "Tensão de tração",
    "thickness": "Menor dimensão",
    "torsion modulus": "Módulo resistente à torção",
    "torsion stress": "Tensão de torção",
    "utilisation": "Aproveitamento",
    "width": "Largura",
}

_OPTIONS: dict[Enum, str] = {
    Supports.PINNED_PINNED: "Biapoiada",
    Supports.CANTILEVER: "Balanço",
    Supports.FIXED_FIXED: "Biengastada",
    Supports.FIXED_PINNED: "Engaste e apoio",
    LoadDuration.PERMANENT: "Permanente, mais de dez anos",
    LoadDuration.LONG: "Longa, de seis meses a dez anos",
    LoadDuration.MEDIUM: "Média, de uma semana a seis meses",
    LoadDuration.SHORT: "Curta, menos de uma semana",
    LoadDuration.INSTANTANEOUS: "Instantânea",
    PermanentType.STEEL_OR_EQUIPMENT: "Aço ou equipamento fixo",
    PermanentType.TIMBER_PRECAST_OR_INDUSTRIALISED: "Madeira, pré-moldado ou industrializado",
    PermanentType.CAST_IN_PLACE: "Moldado no local",
    PermanentType.INDUSTRIALISED_WITH_SITE_ADDITIONS: "Industrializado com adições no local",
    PermanentType.GENERAL_CONSTRUCTION: "Construção em geral",
    VariableType.RESIDENTIAL: "Uso residencial",
    VariableType.COMMERCIAL: "Uso comercial, escritório ou público",
    VariableType.STORAGE_GARAGE_OR_ROOF: "Depósito, garagem ou cobertura",
    VariableType.WIND: "Vento",
    VariableType.TEMPERATURE: "Temperatura",
    VariableType.FOOTBRIDGE: "Passarela",
    VariableType.ROAD_BRIDGE: "Ponte rodoviária",
    VariableType.RAILWAY_BRIDGE: "Ponte ferroviária",
    VariableType.CRANE_RUNWAY: "Viga de ponte rolante",
    VariableType.SILO_OR_TANK: "Silo ou reservatório",
    EndConditions.FIXED_FIXED: "Engastada nas duas pontas",
    EndConditions.PINNED_FIXED: "Rotulada e engastada",
    EndConditions.PINNED_PINNED: "Rotulada nas duas pontas",
    EndConditions.SWAY_FIXED_FIXED: "Sem rotação nas pontas, uma desloca",
    EndConditions.FREE_FIXED: "Engastada e livre",
    EndConditions.SWAY_FIXED_PINNED: "Rotulada, outra desloca sem girar",
    MoistureClass.CLASS_1: "Classe 1, umidade até 65%",
    MoistureClass.CLASS_2: "Classe 2, umidade de 65% a 75%",
    MoistureClass.CLASS_3: "Classe 3, umidade de 75% a 85%",
    MoistureClass.CLASS_4: "Classe 4, umidade acima de 85%",
}


def check_name(name: str) -> str:
    return _CHECKS.get(name, name)


def omission(text: str) -> str:
    """Text of something that the program did not check."""
    return _OMISSIONS.get(text, text)


def option(value: Enum) -> str:
    """Name of an option of the program, such as a type of support."""
    return _OPTIONS[value]


def action(name: str) -> str:
    """Name of an action. The user's own names stay as they are."""
    return "Peso próprio" if name == SELF_WEIGHT.name else name


def step_name(step: Step) -> str:
    text = _STEPS.get(step.name)
    if text is None:
        base, separator, axis = step.name.rpartition(" about ")
        translated = _STEPS.get(base)
        if not (separator and translated):
            return step.name
        text = f"{translated} em torno de {axis}"
    return f"{text}: {action(step.subject)}" if step.subject else text


def clause(text: str) -> str:
    """Clause or table, such as "Tabela 4"."""
    return text.replace("Table", "Tabela")


def combination(check: Check, *, short: bool = False) -> str:
    """Combination of actions that gives the result, such as "1,35 Cobertura".

    ``short`` writes the self-weight as "PP".
    """

    def label(name: str) -> str:
        return "PP" if short and name == SELF_WEIGHT.name else action(name)

    return " + ".join(
        label(name) if factor == 1 else f"{number(factor)} {label(name)}"
        for name, factor in check.factors
    )
