import streamlit as st
from neo4j import GraphDatabase
from pyvis.network import Network
import streamlit.components.v1 as components

# --- Neo4j Credentials ---
NEO4J_URI = "bolt://107.21.198.63:7687"
NEO4J_USER = "neo4j"
NEO4J_PASSWORD = "Ascentt-GraphDB"

# --- Connect to Neo4j ---
driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))

def run_cypher(query):
    try:
        with driver.session() as session:
            result = session.run(query)
            return result.data()
    except Exception as e:
        return e



# --- Streamlit UI ---
st.set_page_config(layout="wide")

# Utility functions (must be defined before use)
def get_id(x):
    if hasattr(x, 'id'):
        return str(x.id)
    elif isinstance(x, dict) and 'id' in x:
        return str(x['id'])
    else:
        return str(x)

def get_label(x):
    # Return the node type/label from the graph, or fallback to 'Node'.
    if hasattr(x, 'labels'):
        # If multiple labels, join with comma
        label = ','.join(list(x.labels)) if x.labels else "Node"
    elif isinstance(x, dict) and 'labels' in x and x['labels']:
        label = ','.join(x['labels'])
    else:
        label = "Node"
    # If label is 'Node', try to use the 'Type' or 'type' key if present
    if label == "Node" and isinstance(x, dict):
        if 'Type' in x and x['Type']:
            return str(x['Type'])
        elif 'type' in x and x['type']:
            return str(x['type'])
    return label

def get_type(x):
    if hasattr(x, 'type'):
        return x.type
    elif isinstance(x, dict) and 'type' in x:
        return x['type']
    else:
        return ""

query = st.text_area("Enter Cypher Query:", value="MATCH (n)-[r]->(m) RETURN n, r, m LIMIT 25")
if 'graph_nodes' not in st.session_state:
    st.session_state['graph_nodes'] = set()
if 'graph_edges' not in st.session_state:
    st.session_state['graph_edges'] = set()
if 'graph_data' not in st.session_state:
    st.session_state['graph_data'] = []

def add_to_graph(data):
    for row in data:
        if not all(k in row for k in ("n", "m", "r")):
            continue
        n = row["n"]
        m = row["m"]
        r = row["r"]
        nid = get_id(n)
        mid = get_id(m)
        edge = (nid, mid, get_type(r))
        if nid not in st.session_state['graph_nodes']:
            st.session_state['graph_nodes'].add(nid)
        if mid not in st.session_state['graph_nodes']:
            st.session_state['graph_nodes'].add(mid)
        if edge not in st.session_state['graph_edges']:
            st.session_state['graph_edges'].add(edge)
        st.session_state['graph_data'].append(row)

if st.button("Run Query"):
    if not query.strip():
        st.error("Query cannot be empty.")
    else:
        data = run_cypher(query)
        if isinstance(data, Exception):
            st.error(f"Cypher error: {data}")
        elif not data:
            st.warning("No results found.")
        else:
            st.session_state['graph_nodes'] = set()
            st.session_state['graph_edges'] = set()
            st.session_state['graph_data'] = []
            add_to_graph(data)

# Parse all expanded node IDs from query param (comma-separated)
expanded_ids = []
ids_param = st.query_params.get('pyvis_node_id', [None])[0]
if ids_param and ids_param != 'None':
    expanded_ids = [i for i in ids_param.split(',') if i]

# Only expand new relationships not already in the graph
already_expanded = set()
for node_id in expanded_ids:
    if node_id in already_expanded:
        continue
    already_expanded.add(node_id)
    # Only show info and JSON for the most recently expanded node
    show_json = (node_id == expanded_ids[-1])
    rel_query = f"MATCH (n)-[r]-(m) WHERE id(n) = {node_id} RETURN n, r, m"
    rel_data = run_cypher(rel_query)
    if isinstance(rel_data, Exception):
        st.error(f"Cypher error: {rel_data}")
    elif rel_data:
        add_to_graph(rel_data)
        if show_json:
            st.info(f"Fetching all relationships for node ID: {node_id}")
            st.subheader("All Relationships for Selected Node (JSON)")
            st.json(rel_data)

# Render the graph from session state
net = Network(height="800px", width="100%", notebook=False, directed=True)
label_color_map = {}
rel_color_map = {}
color_index = {'value': 0}
rel_color_index = {'value': 0}

palette = [
    "#6366F1", # Indigo
    "#F59E42", # Orange
    "#10B981", # Emerald
    "#F43F5E", # Rose
    "#EAB308", # Amber
    "#3B82F6", # Blue
    "#8B5CF6", # Violet
    "#F472B6", # Pink
    "#22D3EE", # Cyan
    "#A3E635", # Lime
    "#F87171", # Red
    "#34D399", # Green
    "#60A5FA", # Light Blue
    "#FBBF24", # Yellow
    "#A78BFA", # Purple
]

def get_color(label):
    if label not in label_color_map:
        label_color_map[label] = palette[color_index['value'] % len(palette)]
        color_index['value'] += 1
    return label_color_map[label]

def get_rel_color(rel_type):
    if rel_type not in rel_color_map:
        rel_color_map[rel_type] = palette[rel_color_index['value'] % len(palette)]
        rel_color_index['value'] += 1
    return rel_color_map[rel_type]

status_color_map = {
    "Within Limit": "#10B981", # Green
    "Over Limit": "#F43F5E",   # Red
    "Warning": "#EAB308",      # Yellow
    "Unknown": "#A3A3A3",      # Gray
}

def get_node_color(node, default_color):
    if isinstance(node, dict):
        status = node.get("Guide_Status")
        if status and status in status_color_map:
            return status_color_map[status]
        if 'color' in node:
            return node['color']
    return default_color

def make_tooltip(node, color, node_id):
    if isinstance(node, dict):
        lines = [
            f'{get_label(node)}',
            f'ID: {node_id}'
        ]
        for k, v in node.items():
            lines.append(f'{k}: {v}')
        return '\n'.join(lines)
    else:
        return f'{get_label(node)}\nID: {node_id}'

for row in st.session_state['graph_data']:
    if not all(k in row for k in ("n", "m", "r")):
        continue
    n = row["n"]
    m = row["m"]
    r = row["r"]
    nid = get_id(n)
    mid = get_id(m)
    nlabel = get_label(n)
    mlabel = get_label(m)
    ncolor = get_node_color(n, get_color(nlabel))
    mcolor = get_node_color(m, get_color(mlabel))
    net.add_node(
        nid,
        label=nlabel,
        title=make_tooltip(n, ncolor, nid),
        color=ncolor
    )
    net.add_node(
        mid,
        label=mlabel,
        title=make_tooltip(m, mcolor, mid),
        color=mcolor
    )
    rel_type = get_type(r)
    net.add_edge(
        nid, mid,
        label=rel_type,
        color=get_rel_color(rel_type)
    )

# Add double-click event to fetch and display all relationships for a node (Streamlit session_state workaround)
custom_js = '''
<script type="text/javascript">
function addDoubleClickListener(network) {
    network.on("doubleClick", function(params) {
        if (params.nodes.length > 0) {
            const nodeId = params.nodes[0];
            window.parent.postMessage({type: 'pyvis_node_id', nodeId: nodeId}, '*');
        }
    });
}
if (window.network) { addDoubleClickListener(window.network); }
window.addEventListener('message', function(event) {
    if (event.data && event.data.type === 'pyvis_node_id') {
        const nodeId = event.data.nodeId;
        // Append to existing pyvis_node_id param if present
        const params = new URLSearchParams(window.location.search);
        let ids = params.get('pyvis_node_id');
        let idList = ids ? ids.split(',') : [];
        if (!idList.includes(nodeId)) {
            idList.push(nodeId);
        }
        params.set('pyvis_node_id', idList.join(','));
        window.location.search = '?' + params.toString();
    }
});
</script>
'''
full_width_style = """
<style>
html, body, #mynetwork {
    height: 800px !important;
    width: 100% !important;
    margin: 0;
    padding: 0;
    overflow: hidden;
}
</style>
"""
net.save_graph("graph.html")
with open("graph.html", "r", encoding="utf-8") as HtmlFile:
    source_code = HtmlFile.read()
source_code += custom_js
source_code = full_width_style + source_code
components.html(source_code, height=800, width=1920)
