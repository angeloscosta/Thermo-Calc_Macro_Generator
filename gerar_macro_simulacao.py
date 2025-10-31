import os


def converter_para_kelvin(temperatura, temp_unidade):
    temp_label = f"TEMPERATURE-{temp_unidade}"
    if temp_unidade == "CELSIUS":
        temperatura_kelvin = temperatura + 273.15
    elif temp_unidade == "KELVIN":
        temperatura_kelvin = temperatura
    else:
        raise ValueError("temp_unidade deve ser 'CELSIUS' ou 'KELVIN'")
    return temperatura_kelvin, temp_label


def converter_para_pascal(pressao, pressao_unidade):
    if pressao_unidade == "BAR":
        pressao_pascal = pressao * 100000
    elif pressao_unidade == "PASCAL":
        pressao_pascal = pressao
    else:
        raise ValueError("pressao_unidade deve ser 'BAR' ou 'PASCAL'")
    return pressao_pascal


def gerar_condicao_equimolar(elementos, fixados):
    condicoes = {}
    variaveis_livres = len(elementos)
    for elemento_fixo, fracao_fixa in fixados.items():
        condicoes[elemento_fixo] = fracao_fixa
        variaveis_livres -= 1
    fracao_outros = (1 - sum(condicoes.values())) / (variaveis_livres)

    for elem in elementos:  # último calculado automaticamente
        if not elem in condicoes.keys() and variaveis_livres > 1:
            condicoes[elem] = fracao_outros
            variaveis_livres -= 1
    return condicoes


def gerar_bateria_de_simulacoes(elemento, porcentuais):
    simulacoes = []
    for porcentual in porcentuais:
        simulacoes.append(
            {
                elemento: porcentual / 100,
            }
        )
    return simulacoes


def gerar_macro(sistema, equilibrio, config_graf, bateria):
    ## SISTEMA
    DATABASE = sistema["banco_de_dados"]
    ELEMENTOS = sistema["elementos"]
    SISTEMA_NOME = "".join(sorted(sistema["elementos"]))

    ## EQUILÍBRIO
    TEMPERATURA_EQUILIBRIO, TEMP_UNIT = equilibrio["temperatura"]
    TEMPERATURA_EQUILIBRIO_K, TEMP_LABEL = converter_para_kelvin(
        TEMPERATURA_EQUILIBRIO, TEMP_UNIT
    )
    PRESSAO, PRESSAO_UNIDADE = equilibrio["pressao"]
    NUMERO_MOLS = equilibrio["numero_mols"]

    ## GRÁFICO
    TEMPERATURA_MIN, TEMPERATURA_MAX, TEMPERATURA_STEP = config_graf.values()

    ## ARQUIVAÇÃO
    DIR_NOME = f"../Thermo-Calc_Macros/{DATABASE}_{SISTEMA_NOME}_T_{int(TEMPERATURA_EQUILIBRIO)}_{TEMP_UNIT}_P_{int(PRESSAO)}_{PRESSAO_UNIDADE}"
    MACRO_NOME = f"{DATABASE}_{SISTEMA_NOME}_T_{int(TEMPERATURA_EQUILIBRIO)}_{TEMP_UNIT}_P_{int(PRESSAO)}_{PRESSAO_UNIDADE}.tcm"

    try:
        os.makedirs(DIR_NOME)
    except FileExistsError:
        pass

    # Cabeçalho
    macro_linhas = []
    macro_linhas.append("@@" + "=" * 70)
    macro_linhas.append(f"@@ Sistema: {SISTEMA_NOME}")
    macro_linhas.append(f"@@ Banco de dados: {DATABASE}")
    macro_linhas.append(f"@@ Temperatura: {TEMPERATURA_EQUILIBRIO} {TEMP_UNIT}")
    macro_linhas.append(f"@@ Pressão: {PRESSAO} Pa")
    macro_linhas.append(
        f"@@ Range temperatura (One Axis): {TEMPERATURA_MIN}-{TEMPERATURA_MAX} {TEMP_UNIT}"
    )
    macro_linhas.append(f"@@ Incremento: {TEMPERATURA_STEP} {TEMP_UNIT}")
    macro_linhas.append(f"@@ Diretório de saída: {DIR_NOME}/")
    macro_linhas.append("@@" + "=" * 70)
    macro_linhas.append("")

    # Parte 0: Log do Sistema
    macro_linhas.append("@@ Parte 0: Log do Sistema")
    macro_linhas.append("GOTO_MODULE SYS")
    macro_linhas.append(f"SET_LOG_FILE {DIR_NOME}/{SISTEMA_NOME}.txt")
    macro_linhas.append("SET_ECHO")
    macro_linhas.append("")

    # Parte 1: Definição do Sistema
    macro_linhas.append("@@ Parte 1: Definição do Sistema")
    macro_linhas.append("GOTO_MODULE DATA")
    macro_linhas.append(f"SWITCH_DATABASE {DATABASE}")
    macro_linhas.append(f"DEFINE_SYSTEM {' '.join(ELEMENTOS)}")
    macro_linhas.append("GET_DATA")
    macro_linhas.append("GOTO_MODULE POLY")
    macro_linhas.append(f"SET-CONDITION P={PRESSAO} N={NUMERO_MOLS}")
    macro_linhas.append(f"SET-CONDITION T={TEMPERATURA_EQUILIBRIO_K}")
    macro_linhas.append("")

    for fixados in bateria:
        condicoes = gerar_condicao_equimolar(sistema_1, fixados)
        rotulo = f"{DATABASE}_{SISTEMA_NOME}_"
        for elemento_fixo, fracao_fixa in fixados.items():
            rotulo += f"{elemento_fixo}_{int(fracao_fixa * 100)}_"

        rotulo += f"T_{int(TEMPERATURA_EQUILIBRIO)}_{TEMP_UNIT}_P_{int(PRESSAO)}_{PRESSAO_UNIDADE}"

        # Parte 2: Single Equilibrium - Composição e Constituição
        macro_linhas.append(
            "@@ Parte 2: Single Equilibrium - Composição e Constituição"
        )

        for elem, frac in condicoes.items():
            macro_linhas.append(f"SET_CONDITION X({elem})={frac:.6f}")

        # Calcular equilíbrio
        macro_linhas.append("COMPUTE_EQUILIBRIUM")
        macro_linhas.append(f"LIST_EQUILIBRIUM {rotulo}_composicao.txt VXNS")
        macro_linhas.append("")

        # Parte 3: Cálculo Ponto a Ponto para o gráfico
        macro_linhas.append("@@ Parte 3: Cálculo Ponto a Ponto para o gráfico")
        macro_linhas.append(
            f"SET_AXIS_VARIABLE 1 T {TEMPERATURA_MIN} {TEMPERATURA_MAX} {TEMPERATURA_STEP}"
        )
        macro_linhas.append("STEP_WITH_OPTIONS NORMAL")
        macro_linhas.append("")

        # Parte 4: One Axis - Gráfico - Celsius
        macro_linhas.append("@@ Parte 4: One Axis - Gráfico - Celsius")
        macro_linhas.append("POST")
        macro_linhas.append(f"SET_DIAGRAM_AXIS X {TEMP_LABEL}")
        macro_linhas.append("SET_DIAGRAM_AXIS Y NP(*) *")
        macro_linhas.append("SET_AXIS_TEXT Y N")
        macro_linhas.append("Amount of all phases [mol]")
        macro_linhas.append("SET_LABEL_CURVE_OPTION D")
        macro_linhas.append("PLOT_DIAGRAM")
        macro_linhas.append(f'LIST_DATA_TABLE "{rotulo}_grafico.txt" Y')
        macro_linhas.append(f"DUMP_DIAGRAM png {rotulo}_figura.png Y")
        macro_linhas.append(f"MAKE {rotulo}_exp_grafico.exp Y")
        macro_linhas.append("BACK")
        macro_linhas.append("")

        macro_linhas.append("@@ Parte 5: Salvar workspace e sair")
        macro_linhas.append("GOTO_MODULE POLY")
        macro_linhas.append(f"SAVE_WORKSPACES {DIR_NOME}/{rotulo} Y")
        macro_linhas.append("")

        # macro_linhas.append("SET_INTERACTIVE")
        # macro_linhas.append("EXIT")
        # macro_linhas.append("")

    # ============================================================================
    # SALVAR MACRO
    # ============================================================================
    # PATH =
    with open(f"{DIR_NOME}/{MACRO_NOME}", "w", encoding="utf-8") as arquivo:
        arquivo.write("\n".join(macro_linhas))


sistema_1 = {
    "banco_de_dados": "TCHEA4",
    # "elementos": ["Ti", "V", "Cr", "Nb", "Fe"],
    "elementos": ["Ti", "V", "Cr", "Nb", "Mn"],
    # "elementos": ["Ti", "V", "Cr", "Nb", "Ni"],
}

# sistema_1 = {
#     "banco_de_dados": "FEDEMO",
#     "elementos": ["Fe", "Mn"],
# }

equilibrio_1 = {
    "temperatura": (500, "CELSIUS"),
    # "temperatura": (300, "KELVIN"),
    "pressao": (1, "BAR"),
    "numero_mols": 1,
}

configuracoes_grafico_1 = {
    "temp_min": 500,
    "temp_max": 3000,
    "step": 50,
}

percentuais_1 = [5, 10, 15, 20, 25, 30]
# percentuais_1 = [i for i in range(5, 31, 5)]
bateria_1 = []
for elem in sistema_1["elementos"]:
    bateria_1.extend(gerar_bateria_de_simulacoes(elem, percentuais_1))

gerar_macro(
    sistema=sistema_1,
    equilibrio=equilibrio_1,
    config_graf=configuracoes_grafico_1,
    bateria=bateria_1,
)
