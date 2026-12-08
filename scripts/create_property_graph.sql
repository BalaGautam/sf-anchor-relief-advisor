-- City-Wide 10-Corridor San Francisco Property Graph DDL (Isolated in a4i_anchor_v1)
-- Uses corridor-namespaced keys for Business (`business_id`), EmployerBlock (`corridor_block_id`),
-- Supplies (`edge_id`), and DrawsFootfall (`edge_id`) so adjacent corridors (e.g. Central Market <->
-- Market/Castro, Mission Street <-> 24th St) have ZERO duplicate keys and ZERO cross-corridor leakage.

CREATE OR REPLACE PROPERTY GRAPH `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.corridor_graph`
  NODE TABLES (
    `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_businesses_linked` AS Business
      KEY (business_id)
      LABEL Business
      PROPERTIES (
        business_id,
        raw_business_id,
        name,
        address,
        naics,
        naics4,
        corridor,
        corridor_prefix,
        latitude,
        longitude,
        tract_id,
        tract_poverty_rate,
        tract_no_vehicle_rate,
        tract_assistance_rate,
        tract_median_income,
        footfall_block_count,
        total_worker_share,
        downstream_buyer_count,
        upstream_supplier_count,
        sba_loan_count,
        sba_total_approval,
        has_sba_charge_off,
        sba_lenders
      ),
    `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_employer_blocks_all` AS EmployerBlock
      KEY (corridor_block_id)
      LABEL EmployerBlock
      PROPERTIES (
        corridor_block_id,
        block_id,
        tract,
        jobs,
        lat,
        lon,
        corridor,
        corridor_prefix
      )
  )
  EDGE TABLES (
    `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_supplies_all` AS Supplies
      KEY (edge_id)
      SOURCE KEY (supplier_id) REFERENCES Business (business_id)
      DESTINATION KEY (buyer_id) REFERENCES Business (business_id)
      LABEL Supplies
      PROPERTIES (
        edge_id,
        intensity,
        metres,
        corridor
      ),
    `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_draws_footfall_all` AS DrawsFootfall
      KEY (edge_id)
      SOURCE KEY (corridor_block_id) REFERENCES EmployerBlock (corridor_block_id)
      DESTINATION KEY (business_id) REFERENCES Business (business_id)
      LABEL DrawsFootfall
      PROPERTIES (
        edge_id,
        block_id,
        worker_share,
        metres,
        corridor
      )
  );
