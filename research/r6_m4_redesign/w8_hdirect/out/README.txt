out/ is OPERATOR / REFEREE-SIDE data.
laws_dmsim.npz, aer_counts.npz, kf0_laws_dmsim.npz, ldirect_laws_dmsim.npz and aer/*.npz carry per-file arrays named '<ID>|<setting>';
the key of a file can be computed from its law or counts. Never give out/ (or qasm/, ops/) to the analyst.
The *.json summaries in out/ are key-free aggregates (per-key values only in KEY order, without IDs).
