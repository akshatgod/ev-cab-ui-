import streamlit as st
import matplotlib.pyplot as plt
import networkx as nx
import random
import heapq

# ----------------------------
# Backend Classes
# ----------------------------

class Bus:
    def __init__(self, range_km=300, charge_time=2):
        self.range_km = range_km
        self.charge_time = charge_time
        self.clients = {}

    def add_client(self, client_id, loc, priority=1):
        self.clients[client_id] = {'loc': loc, 'priority': priority}


class EVBus(Bus):
    def __init__(self, range_km=300, charge_time=2, efficiency=0.15):
        super().__init__(range_km, charge_time)
        self.efficiency = efficiency

    def battery_drain(self, distance_km, speed_kmh=60):
        time_h = distance_km / speed_kmh
        if time_h == 0:
            return 0
        steps = 20
        dt = time_h / steps
        drain = 0
        v2 = speed_kmh ** 2

        for i in range(steps):
            t1 = i * dt
            t2 = (i + 1) * dt

            p1 = self.efficiency * v2 * (1 + 0.1 * (t1 / time_h))
            p2 = self.efficiency * v2 * (1 + 0.1 * (t2 / time_h))

            drain += (p1 + p2) / 2 * dt

        return min(drain * speed_kmh, self.range_km * self.efficiency)


class RoutePlanner:
    def __init__(self):
        self.graph = {
            'A': {'B': (100, 0.1), 'C': (150, 0.3)},
            'B': {'A': (100, 0.1), 'D': (100, 0.2), 'C': (50, 0.05)},
            'C': {'A': (150, 0.3), 'B': (50, 0.05), 'D': (80, 0.15)},
            'D': {'B': (100, 0.2), 'C': (80, 0.15)}
        }

    def dijkstra(self, start, end):
        pq = [(0, start, [])]
        visited = set()

        while pq:
            cost, node, path = heapq.heappop(pq)

            if node in visited:
                continue

            visited.add(node)
            path = path + [node]

            if node == end:
                return path, cost

            for neigh, (dist, prob) in self.graph[node].items():
                penalty = dist * (1 + prob * 2)
                heapq.heappush(pq, (cost + penalty, neigh, path))

        return None, float("inf")

    def probabilistic_route(self, start, end, num_sims=100):
        best = None

        for _ in range(num_sims):
            path, base_cost = self.dijkstra(start, end)
            if path:
                delay_sum = sum(
                    self.graph[path[i]][path[i + 1]][1]
                    for i in range(len(path) - 1)
                )
                sim_cost = base_cost * random.uniform(1 - delay_sum, 1 + delay_sum)

                if not best or sim_cost < best[1]:
                    best = (path, sim_cost)

        return best if best else (None, float("inf"))


# ------------------------------------------------
# Streamlit App UI
# ------------------------------------------------

st.set_page_config(page_title="EV Bus Sales Office Simulator", layout="wide")
st.title("🚍 EV Bus Sales Office Simulator")

if "bus" not in st.session_state:
    st.session_state.bus = EVBus(range_km=300)

if "planner" not in st.session_state:
    st.session_state.planner = RoutePlanner()

bus = st.session_state.bus
planner = st.session_state.planner

tab1, tab2, tab3, tab4 = st.tabs(["Bus Setup", "Route Planner", "Power Calc", "Simulate Day"])


# ------------------------------------------------
# TAB 1: BUS SETUP
# ------------------------------------------------

with tab1:
    st.header("EV Bus Configuration")

    # **PERMANENT FIX APPLIED HERE**
    new_range = st.number_input(
        "Range (km, 300–480):",
        min_value=300,
        max_value=480,
        value=int(bus.range_km),
        step=1
    )

    if st.button("Update Bus"):
        st.session_state.bus.range_km = new_range
        st.success(f"Updated Bus Range → {new_range} km")
        st.rerun()

    st.subheader("Add Client")

    col1, col2 = st.columns(2)
    cid = col1.text_input("Client ID:")
    loc = col2.selectbox("Location:", list(planner.graph.keys()))

    priority = st.slider("Priority", 1, 5, 1)

    if st.button("Add Client"):
        if cid:
            bus.add_client(cid, loc, priority)
            st.success(f"Client {cid} added at {loc}")
        else:
            st.error("Client ID cannot be empty.")

    st.subheader("Current Clients")
    if bus.clients:
        for cid, data in bus.clients.items():
            st.write(f"• **{cid}** — {data['loc']} (Priority {data['priority']})")
    else:
        st.info("No clients added yet.")


# ------------------------------------------------
# TAB 2: ROUTE PLANNER
# ------------------------------------------------

with tab2:
    st.header("Route Planner")

    start, end = st.columns(2)
    start_loc = start.selectbox("Start", list(planner.graph.keys()))
    end_loc = end.selectbox("End", list(planner.graph.keys()))

    sims = st.slider("Simulation Runs", 10, 200, 100)

    if st.button("Plan Route"):
        path, cost = planner.probabilistic_route(start_loc, end_loc, sims)

        if not path:
            st.error("No route found!")
        else:
            dist = sum(planner.graph[path[i]][path[i + 1]][0] for i in range(len(path) - 1))
            delay = sum(planner.graph[path[i]][path[i + 1]][1] for i in range(len(path) - 1))

            st.success(f"Optimal Path: {' → '.join(path)}")
            st.write(f"Total Distance: **{dist} km**")
            st.write(f"Delay Risk: **{delay * 100:.1f}%**")

            G = nx.Graph()
            for a, nbrs in planner.graph.items():
                for b, (d, _) in nbrs.items():
                    G.add_edge(a, b, weight=d)

            fig, ax = plt.subplots(figsize=(7, 4))
            pos = {'A': (0, 0), 'B': (1, 1), 'C': (1, -1), 'D': (2, 0)}

            nx.draw(G, pos, with_labels=True, node_color="lightblue", node_size=600, ax=ax)
            nx.draw_networkx_edges(G, pos, edgelist=list(zip(path, path[1:])), edge_color="red", width=3)

            st.pyplot(fig)
            plt.close(fig)


# ------------------------------------------------
# TAB 3: POWER CALCULATOR
# ------------------------------------------------

with tab3:
    st.header("Battery Power Calculator")

    dist = st.number_input("Distance (km)", min_value=0.0, value=200.0)
    speed = st.number_input("Speed (km/h)", min_value=1.0, value=60.0)

    if st.button("Calculate Drain"):
        drain = bus.battery_drain(dist, speed)
        percent = (drain / (bus.range_km * bus.efficiency)) * 100

        st.success(f"Battery Used: **{percent:.1f}%**  ({drain:.2f} kWh)")

        time_h = dist / speed if dist > 0 else 1
        times = [i * time_h / 20 for i in range(21)]
        powers = [bus.efficiency * (speed ** 2) * (1 + 0.1 * (t / time_h)) for t in times]

        fig, ax = plt.subplots(figsize=(7, 4))
        ax.plot(times, powers, linewidth=2)
        ax.set_xlabel("Time (h)")
        ax.set_ylabel("Power (kW)")
        ax.set_title("Power Curve (Trapezoidal Integration)")

        st.pyplot(fig)
        plt.close(fig)


# ------------------------------------------------
# TAB 4: FULL SIMULATION
# ------------------------------------------------

with tab4:
    st.header("Simulate Entire Day")

    if st.button("Run Simulation"):
        path, _ = planner.probabilistic_route("A", "D", 100)

        total_dist = sum(planner.graph[path[i]][path[i + 1]][0] for i in range(len(path) - 1))
        drain = bus.battery_drain(total_dist)
        delay = sum(planner.graph[path[i]][path[i + 1]][1] for i in range(len(path) - 1))

        output = f"""
=== EV BUS DAY SIMULATION ===

Bus Range: {bus.range_km} km
Route: {' → '.join(path)}
Total Distance: {total_dist} km
Battery Drain: {drain:.2f} kWh ({delay*100:.1f}% delay risk)

Clients:
"""

        for client, info in bus.clients.items():
            output += f"  - {client}: {info['loc']} (Priority {info['priority']})\n"

        st.text_area("Simulation Report", output, height=300)

