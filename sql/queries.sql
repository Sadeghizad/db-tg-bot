query:
  - |
    SELECT c.contract_no, c.subject, c.contract_type, c.status,
           c.initial_amount,
           COALESCE(SUM(a.change_amount), 0) AS appendix_sum,
           c.initial_amount + COALESCE(SUM(a.change_amount), 0) AS current_amount,
           COUNT(DISTINCT a.appendix_no) AS appendix_count
    FROM contracts c
    LEFT JOIN appendices a ON a.contract_no = c.contract_no
    GROUP BY c.contract_no
    ORDER BY c.contract_no;
  - |
    SELECT c.contract_no, c.subject,
           COALESCE(SUM(s.gross_amount), 0) AS total_gross,
           COALESCE(SUM(s.received_amount), 0) AS total_received,
           COALESCE(SUM(s.gross_amount - s.received_amount), 0) AS outstanding
    FROM contracts c
    LEFT JOIN statements s ON s.contract_no = c.contract_no
    GROUP BY c.contract_no
    ORDER BY outstanding DESC;
