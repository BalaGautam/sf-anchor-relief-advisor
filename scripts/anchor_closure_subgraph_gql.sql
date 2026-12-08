-- Block 2: Single-Cascade Subgraph Visualization Query (TO_JSON)
-- Returns full node/edge/path JSON for one anchor block -> hit storefronts -> upstream supplier paths
-- Capped at LIMIT 25 to stay legible (never an unreadable hairball).

GRAPH `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.corridor_graph`
MATCH p1 = (e:EmployerBlock {block_id: '060750162002007'})-[f:DrawsFootfall]->(store:Business),
      p2 = ANY SHORTEST (store)<-[s:Supplies]-{1,3}(upstream:Business)
FILTER upstream.business_id != store.business_id
RETURN
  e.block_id AS anchor_block_id,
  store.name AS storefront_name,
  upstream.name AS upstream_name,
  PATH_LENGTH(p2) AS supply_hops_backward,
  TO_JSON(p1) AS footfall_path_json,
  TO_JSON(p2) AS supply_cascade_path_json
ORDER BY supply_hops_backward DESC, f.worker_share DESC
LIMIT 25;
