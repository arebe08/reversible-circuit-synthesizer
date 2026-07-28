from __future__ import annotations

from collections import Counter, defaultdict, deque
from functools import lru_cache
from io import BytesIO
from typing import Iterable

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st


# -----------------------------
# 기본 설정
# -----------------------------
st.set_page_config(
    page_title="3비트 가역회로 최소 게이트 합성기",
    page_icon="⚙️",
    layout="wide",
)

BIT_NAMES = ("A", "B", "C")
STATE_LABELS = tuple(f"{i:03b}" for i in range(8))
IDENTITY = tuple(range(8))


# -----------------------------
# 가역 게이트 정의
# -----------------------------
def bit_mask(bit_index: int) -> int:
    """A=0, B=1, C=2를 각각 4, 2, 1의 비트 마스크로 변환한다."""
    return 1 << (2 - bit_index)


def apply_gate_to_state(
    state: int,
    kind: str,
    controls: tuple[int, ...],
    target: int,
) -> int:
    """하나의 3비트 상태에 NOT/CNOT/Toffoli 게이트를 적용한다."""
    if kind == "NOT":
        return state ^ bit_mask(target)

    control_is_on = all(state & bit_mask(control) for control in controls)
    if control_is_on:
        return state ^ bit_mask(target)
    return state


def make_gate(
    name: str,
    kind: str,
    controls: tuple[int, ...],
    target: int,
) -> dict:
    perm = tuple(
        apply_gate_to_state(state, kind, controls, target)
        for state in range(8)
    )
    return {
        "name": name,
        "kind": kind,
        "controls": controls,
        "target": target,
        "perm": perm,
        "wires": tuple(sorted((*controls, target))),
    }


def build_gate_library() -> tuple[dict, ...]:
    gates: list[dict] = []

    # NOT 3개
    for target in range(3):
        gates.append(
            make_gate(
                f"NOT({BIT_NAMES[target]})",
                "NOT",
                (),
                target,
            )
        )

    # CNOT 6개
    for control in range(3):
        for target in range(3):
            if control == target:
                continue
            gates.append(
                make_gate(
                    f"CNOT({BIT_NAMES[control]}→{BIT_NAMES[target]})",
                    "CNOT",
                    (control,),
                    target,
                )
            )

    # Toffoli 3개
    for target in range(3):
        controls = tuple(bit for bit in range(3) if bit != target)
        gates.append(
            make_gate(
                (
                    f"Toffoli({BIT_NAMES[controls[0]]},"
                    f"{BIT_NAMES[controls[1]]}→{BIT_NAMES[target]})"
                ),
                "TOFFOLI",
                controls,
                target,
            )
        )

    return tuple(gates)


GATES = build_gate_library()


# -----------------------------
# 순열과 BFS
# -----------------------------
def compose_after(
    current: tuple[int, ...],
    gate_perm: tuple[int, ...],
) -> tuple[int, ...]:
    """
    현재 회로 뒤에 새 게이트를 붙인다.
    current가 먼저, gate_perm이 나중에 적용된다.
    """
    return tuple(gate_perm[current[state]] for state in range(8))


def run_sequence(sequence: Iterable[int]) -> tuple[int, ...]:
    current = IDENTITY
    for gate_index in sequence:
        current = compose_after(current, GATES[gate_index]["perm"])
    return current


@st.cache_resource(show_spinner="3비트 가역변환 40,320개를 분석하는 중입니다...")
def build_bfs_database():
    """
    항등변환에서 시작해 12개 기본 게이트로 만들 수 있는
    모든 3비트 가역변환의 최소 거리를 구한다.
    """
    distance: dict[tuple[int, ...], int] = {IDENTITY: 0}
    predecessors: dict[
        tuple[int, ...],
        list[tuple[tuple[int, ...], int]],
    ] = defaultdict(list)
    layer_counts: dict[int, int] = defaultdict(int)
    layer_counts[0] = 1

    queue = deque([IDENTITY])

    while queue:
        current = queue.popleft()
        next_distance = distance[current] + 1

        for gate_index, gate in enumerate(GATES):
            new_perm = compose_after(current, gate["perm"])

            if new_perm not in distance:
                distance[new_perm] = next_distance
                predecessors[new_perm].append((current, gate_index))
                layer_counts[next_distance] += 1
                queue.append(new_perm)

            elif distance[new_perm] == next_distance:
                # 같은 최소 길이로 도달하는 다른 회로도 저장
                predecessors[new_perm].append((current, gate_index))

    return distance, dict(predecessors), dict(layer_counts)


DISTANCE, PREDECESSORS, LAYER_COUNTS = build_bfs_database()


@lru_cache(maxsize=None)
def shortest_path_count(node: tuple[int, ...]) -> int:
    if node == IDENTITY:
        return 1
    return sum(
        shortest_path_count(previous)
        for previous, _ in PREDECESSORS[node]
    )


def sequence_cost(sequence: tuple[int, ...]) -> tuple:
    """
    총 게이트 수는 BFS에서 이미 최소이다.
    같은 최소 길이 중 Toffoli 수를 우선 최소화하고,
    이후 NOT 수와 게이트 인덱스 순으로 결정한다.
    """
    kinds = [GATES[index]["kind"] for index in sequence]
    return (
        kinds.count("TOFFOLI"),
        kinds.count("NOT"),
        sequence,
    )


@lru_cache(maxsize=None)
def preferred_shortest_sequence(
    node: tuple[int, ...],
) -> tuple[int, ...]:
    if node == IDENTITY:
        return ()

    candidates = []
    for previous, gate_index in PREDECESSORS[node]:
        candidate = preferred_shortest_sequence(previous) + (gate_index,)
        candidates.append(candidate)

    return min(candidates, key=sequence_cost)


def enumerate_shortest_sequences(
    node: tuple[int, ...],
    limit: int = 50,
) -> list[tuple[int, ...]]:
    """보고서 확인용으로 최소 회로를 최대 limit개까지 복원한다."""
    results: list[tuple[int, ...]] = []

    def backtrack(
        current: tuple[int, ...],
        reversed_path: list[int],
    ) -> None:
        if len(results) >= limit:
            return

        if current == IDENTITY:
            results.append(tuple(reversed(reversed_path)))
            return

        for previous, gate_index in PREDECESSORS[current]:
            reversed_path.append(gate_index)
            backtrack(previous, reversed_path)
            reversed_path.pop()

    backtrack(node, [])
    return results


# -----------------------------
# 수학적 검증
# -----------------------------
def permutation_matrix(perm: tuple[int, ...]) -> list[list[int]]:
    matrix = [[0 for _ in range(8)] for _ in range(8)]
    for input_state, output_state in enumerate(perm):
        matrix[output_state][input_state] = 1
    return matrix


def circuit_depth(sequence: tuple[int, ...]) -> tuple[int, list[int]]:
    """
    같은 비트를 공유하지 않는 게이트는 같은 층에서 실행할 수 있다고 보고
    논리 게이트 수준의 회로 깊이를 계산한다.
    """
    last_layer = [0, 0, 0]
    assigned_layers: list[int] = []

    for gate_index in sequence:
        wires = GATES[gate_index]["wires"]
        layer = 1 + max(last_layer[wire] for wire in wires)
        for wire in wires:
            last_layer[wire] = layer
        assigned_layers.append(layer)

    return max(assigned_layers, default=0), assigned_layers


def verify_sequence(
    target: tuple[int, ...],
    sequence: tuple[int, ...],
) -> tuple[pd.DataFrame, bool, bool]:
    actual = run_sequence(sequence)

    rows = []
    for input_state in range(8):
        rows.append(
            {
                "입력": STATE_LABELS[input_state],
                "목표 출력": STATE_LABELS[target[input_state]],
                "회로 출력": STATE_LABELS[actual[input_state]],
                "일치 여부": (
                    "일치"
                    if target[input_state] == actual[input_state]
                    else "불일치"
                ),
            }
        )

    # 모든 기본 게이트는 자기역원이므로 역순 적용으로 복원 가능
    reverse_sequence = tuple(reversed(sequence))
    restored = tuple(
        run_sequence_from_state(actual_state, reverse_sequence)
        for actual_state in actual
    )

    return (
        pd.DataFrame(rows),
        actual == target,
        restored == IDENTITY,
    )


def run_sequence_from_state(
    state: int,
    sequence: Iterable[int],
) -> int:
    current = state
    for gate_index in sequence:
        current = GATES[gate_index]["perm"][current]
    return current


# -----------------------------
# 회로도 생성
# -----------------------------
def draw_circuit(sequence: tuple[int, ...]):
    gate_count = len(sequence)
    figure_width = max(7.0, 1.9 * gate_count + 2.4)
    fig, ax = plt.subplots(figsize=(figure_width, 4.1))

    y_positions = {0: 2, 1: 1, 2: 0}
    x_start = 0.3
    x_end = gate_count + 1.0

    for bit_index, bit_name in enumerate(BIT_NAMES):
        y = y_positions[bit_index]
        ax.plot([x_start, x_end], [y, y], linewidth=1.8)
        ax.text(
            x_start - 0.18,
            y,
            bit_name,
            ha="right",
            va="center",
            fontsize=13,
            fontweight="bold",
        )

    for order, gate_index in enumerate(sequence, start=1):
        gate = GATES[gate_index]
        x = float(order)
        target_y = y_positions[gate["target"]]

        if gate["kind"] == "NOT":
            ax.scatter(
                [x],
                [target_y],
                s=440,
                facecolors="white",
                edgecolors="black",
                linewidths=1.8,
                zorder=4,
            )
            ax.text(x, target_y, "X", ha="center", va="center", fontsize=12)

        else:
            all_gate_y = [
                y_positions[wire]
                for wire in (*gate["controls"], gate["target"])
            ]
            ax.plot(
                [x, x],
                [min(all_gate_y), max(all_gate_y)],
                linewidth=1.7,
                zorder=2,
            )

            for control in gate["controls"]:
                control_y = y_positions[control]
                ax.scatter(
                    [x],
                    [control_y],
                    s=70,
                    marker="o",
                    zorder=4,
                )

            ax.scatter(
                [x],
                [target_y],
                s=360,
                facecolors="white",
                edgecolors="black",
                linewidths=1.7,
                zorder=4,
            )
            ax.text(
                x,
                target_y,
                r"$\oplus$",
                ha="center",
                va="center",
                fontsize=19,
                zorder=5,
            )

        short_name = gate["name"].replace("Toffoli", "TOF")
        ax.text(
            x,
            -0.48,
            f"{order}. {short_name}",
            ha="center",
            va="top",
            fontsize=9,
            rotation=20 if gate_count >= 5 else 0,
        )

    ax.set_xlim(-0.15, x_end + 0.2)
    ax.set_ylim(-1.05, 2.55)
    ax.set_title("Minimum 3-bit reversible circuit", fontsize=14)
    ax.axis("off")
    fig.tight_layout()
    return fig


def figure_bytes(fig, file_format: str) -> bytes:
    buffer = BytesIO()
    fig.savefig(
        buffer,
        format=file_format,
        dpi=220,
        bbox_inches="tight",
    )
    buffer.seek(0)
    return buffer.getvalue()


# -----------------------------
# 화면 구성
# -----------------------------
st.title("3비트 가역 논리회로 최소 게이트 합성기")
st.caption(
    "NOT·CNOT·Toffoli 게이트와 너비 우선 탐색을 이용해 "
    "입력한 가역변환의 최소 논리 게이트 회로를 찾고 시각화합니다."
)

with st.expander("탐색 기준과 주의사항", expanded=False):
    st.markdown(
        """
- 입력 순서는 `000, 001, 010, 011, 100, 101, 110, 111`입니다.
- 출력 8개가 모두 달라야 가역변환입니다.
- NOT, CNOT, Toffoli를 각각 논리 게이트 1개로 계산합니다.
- 최소 회로가 여러 개이면 Toffoli 수가 적은 회로를 우선 표시합니다.
- 실제 양자 하드웨어의 네이티브 게이트 분해 비용과는 다를 수 있습니다.
        """
    )

preset = st.selectbox(
    "예시 변환",
    (
        "제어 SWAP",
        "항등변환",
        "B와 C 교환",
        "Toffoli(A,B→C)",
        "직접 입력",
    ),
)

preset_outputs = {
    "제어 SWAP": ("000", "001", "010", "011", "100", "110", "101", "111"),
    "항등변환": STATE_LABELS,
    "B와 C 교환": ("000", "010", "001", "011", "100", "110", "101", "111"),
    "Toffoli(A,B→C)": tuple(
        STATE_LABELS[GATES[11]["perm"][state]]
        for state in range(8)
    ),
    "직접 입력": STATE_LABELS,
}

defaults = preset_outputs[preset]

with st.form("target_form"):
    st.subheader("목표 입출력 관계 입력")
    selected_outputs: list[str] = []

    left, right = st.columns(2)
    for input_state in range(8):
        target_column = left if input_state < 4 else right
        with target_column:
            selected_outputs.append(
                st.selectbox(
                    f"{STATE_LABELS[input_state]} →",
                    STATE_LABELS,
                    index=STATE_LABELS.index(defaults[input_state]),
                    key=f"output_{preset}_{input_state}",
                )
            )

    submitted = st.form_submit_button(
        "최소 회로 합성",
        type="primary",
        use_container_width=True,
    )


if submitted:
    if len(set(selected_outputs)) != 8:
        st.error(
            "출력 상태가 중복되어 가역변환이 아닙니다. "
            "000부터 111까지의 출력이 각각 한 번씩만 나타나야 합니다."
        )
        st.stop()

    target_perm = tuple(int(value, 2) for value in selected_outputs)

    if target_perm not in DISTANCE:
        st.error("현재 게이트 집합으로 목표 변환을 만들 수 없습니다.")
        st.stop()

    minimum_gate_count = DISTANCE[target_perm]
    number_of_minimum_circuits = shortest_path_count(target_perm)
    sequence = preferred_shortest_sequence(target_perm)
    depth, assigned_layers = circuit_depth(sequence)

    gate_names = [GATES[index]["name"] for index in sequence]
    kind_counts = Counter(GATES[index]["kind"] for index in sequence)

    st.success("가역변환으로 판정되었으며 최소 회로 합성이 완료되었습니다.")

    metric_columns = st.columns(5)
    metric_columns[0].metric("최소 게이트 수", minimum_gate_count)
    metric_columns[1].metric("최소 회로 수", number_of_minimum_circuits)
    metric_columns[2].metric("논리 회로 깊이", depth)
    metric_columns[3].metric("CNOT 수", kind_counts["CNOT"])
    metric_columns[4].metric("Toffoli 수", kind_counts["TOFFOLI"])

    st.write("**목표 순열**")
    st.code(str(target_perm), language="text")

    st.subheader("선택된 최소 게이트 배열")
    if not gate_names:
        st.info("항등변환이므로 게이트가 필요하지 않습니다.")
    else:
        gate_table = pd.DataFrame(
            {
                "순서": range(1, len(gate_names) + 1),
                "게이트": gate_names,
                "배치 층": assigned_layers,
            }
        )
        st.dataframe(gate_table, use_container_width=True, hide_index=True)

    verification_df, output_match, reverse_restored = verify_sequence(
        target_perm,
        sequence,
    )

    st.subheader("8개 입력 검증")
    st.dataframe(
        verification_df,
        use_container_width=True,
        hide_index=True,
    )

    verification_columns = st.columns(3)
    verification_columns[0].metric(
        "목표 출력 일치",
        "통과" if output_match else "실패",
    )
    verification_columns[1].metric(
        "역순 적용 복원",
        "통과" if reverse_restored else "실패",
    )
    verification_columns[2].metric(
        "전체 변환 수",
        f"{len(DISTANCE):,}",
    )

    st.subheader("목표 순열행렬")
    matrix_df = pd.DataFrame(
        permutation_matrix(target_perm),
        index=[f"출력 {label}" for label in STATE_LABELS],
        columns=[f"입력 {label}" for label in STATE_LABELS],
    )
    st.dataframe(matrix_df, use_container_width=True)

    st.subheader("자동 생성 최소 회로도")
    circuit_figure = draw_circuit(sequence)
    st.pyplot(circuit_figure, clear_figure=False)

    png_data = figure_bytes(circuit_figure, "png")
    svg_data = figure_bytes(circuit_figure, "svg")

    download_columns = st.columns(2)
    download_columns[0].download_button(
        "회로도 PNG 저장",
        data=png_data,
        file_name="minimum_reversible_circuit.png",
        mime="image/png",
        use_container_width=True,
    )
    download_columns[1].download_button(
        "회로도 SVG 저장",
        data=svg_data,
        file_name="minimum_reversible_circuit.svg",
        mime="image/svg+xml",
        use_container_width=True,
    )
    plt.close(circuit_figure)

    with st.expander("모든 최소 회로 확인", expanded=False):
        display_limit = 50
        sequences = enumerate_shortest_sequences(
            target_perm,
            limit=display_limit,
        )

        rows = []
        for number, candidate in enumerate(sequences, start=1):
            candidate_names = [
                GATES[index]["name"]
                for index in candidate
            ]
            candidate_counts = Counter(
                GATES[index]["kind"]
                for index in candidate
            )
            candidate_depth, _ = circuit_depth(candidate)

            rows.append(
                {
                    "번호": number,
                    "게이트 배열": " → ".join(candidate_names) or "항등변환",
                    "깊이": candidate_depth,
                    "NOT": candidate_counts["NOT"],
                    "CNOT": candidate_counts["CNOT"],
                    "Toffoli": candidate_counts["TOFFOLI"],
                }
            )

        st.dataframe(
            pd.DataFrame(rows),
            use_container_width=True,
            hide_index=True,
        )

        if number_of_minimum_circuits > display_limit:
            st.caption(
                f"최소 회로가 많아 앞의 {display_limit}개만 표시했습니다."
            )

    with st.expander("전체 BFS 거리 분포", expanded=False):
        layer_df = pd.DataFrame(
            {
                "최소 게이트 수": sorted(LAYER_COUNTS),
                "해당 변환 수": [
                    LAYER_COUNTS[depth_value]
                    for depth_value in sorted(LAYER_COUNTS)
                ],
            }
        )
        st.dataframe(layer_df, use_container_width=True, hide_index=True)
        st.caption(
            f"총 {sum(LAYER_COUNTS.values()):,}개의 가역변환, "
            f"최대 최소 게이트 수 {max(LAYER_COUNTS)}"
        )
