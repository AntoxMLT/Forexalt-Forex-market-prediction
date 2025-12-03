-- Compiled tests for forex_data

-- Test: not_null_date

        -- Test: Not null constraint on date

        

        WITH null_positions AS (
            SELECT ROW_NUMBER() OVER() AS row_pos
            FROM public.forex_data
            WHERE date IS NULL
            LIMIT 10
        )
        SELECT
            'date' AS column_name,
            (SELECT COUNT(*) FROM public.forex_data WHERE date IS NULL) AS failed_rows,
            (SELECT COUNT(*) FROM public.forex_data) AS total_rows,
            'Null values found in date' AS message,
            CONCAT('Row positions: ', STRING_AGG(row_pos::text, ', ')) AS invalid_examples
        FROM null_positions
        HAVING (SELECT COUNT(*) FROM public.forex_data WHERE date IS NULL) > 0
    

-- Test: unique_date

        -- Test: Unique constraint on date

        

        WITH duplicates AS (
            SELECT date, COUNT(*) AS cnt
            FROM public.forex_data
            WHERE date IS NOT NULL
            GROUP BY date
            HAVING COUNT(*) > 1
        ),
        limited_duplicates AS (
            SELECT date
            FROM duplicates
            ORDER BY cnt DESC
            LIMIT 10
        )
        SELECT
            'date' AS column_name,
            (SELECT COUNT(*) FROM duplicates) AS failed_rows,
            (SELECT COUNT(*) FROM public.forex_data) AS total_rows,
            'Duplicate values found in date' AS message,
            STRING_AGG(date::text, ', ') AS invalid_examples
        FROM limited_duplicates
        HAVING (SELECT COUNT(*) FROM duplicates) > 0
    

-- Test: not_null_EURUSD

        -- Test: Not null constraint on EURUSD

        

        WITH null_positions AS (
            SELECT ROW_NUMBER() OVER() AS row_pos
            FROM public.forex_data
            WHERE EURUSD IS NULL
            LIMIT 10
        )
        SELECT
            'EURUSD' AS column_name,
            (SELECT COUNT(*) FROM public.forex_data WHERE EURUSD IS NULL) AS failed_rows,
            (SELECT COUNT(*) FROM public.forex_data) AS total_rows,
            'Null values found in EURUSD' AS message,
            CONCAT('Row positions: ', STRING_AGG(row_pos::text, ', ')) AS invalid_examples
        FROM null_positions
        HAVING (SELECT COUNT(*) FROM public.forex_data WHERE EURUSD IS NULL) > 0
    

-- Test: not_null_fed_ir

        -- Test: Not null constraint on fed_ir

        

        WITH null_positions AS (
            SELECT ROW_NUMBER() OVER() AS row_pos
            FROM public.forex_data
            WHERE fed_ir IS NULL
            LIMIT 10
        )
        SELECT
            'fed_ir' AS column_name,
            (SELECT COUNT(*) FROM public.forex_data WHERE fed_ir IS NULL) AS failed_rows,
            (SELECT COUNT(*) FROM public.forex_data) AS total_rows,
            'Null values found in fed_ir' AS message,
            CONCAT('Row positions: ', STRING_AGG(row_pos::text, ', ')) AS invalid_examples
        FROM null_positions
        HAVING (SELECT COUNT(*) FROM public.forex_data WHERE fed_ir IS NULL) > 0
    

-- Test: not_null_US_CPI

        -- Test: Not null constraint on US_CPI

        

        WITH null_positions AS (
            SELECT ROW_NUMBER() OVER() AS row_pos
            FROM public.forex_data
            WHERE US_CPI IS NULL
            LIMIT 10
        )
        SELECT
            'US_CPI' AS column_name,
            (SELECT COUNT(*) FROM public.forex_data WHERE US_CPI IS NULL) AS failed_rows,
            (SELECT COUNT(*) FROM public.forex_data) AS total_rows,
            'Null values found in US_CPI' AS message,
            CONCAT('Row positions: ', STRING_AGG(row_pos::text, ', ')) AS invalid_examples
        FROM null_positions
        HAVING (SELECT COUNT(*) FROM public.forex_data WHERE US_CPI IS NULL) > 0
    

-- Test: not_null_EU_CPI

        -- Test: Not null constraint on EU_CPI

        

        WITH null_positions AS (
            SELECT ROW_NUMBER() OVER() AS row_pos
            FROM public.forex_data
            WHERE EU_CPI IS NULL
            LIMIT 10
        )
        SELECT
            'EU_CPI' AS column_name,
            (SELECT COUNT(*) FROM public.forex_data WHERE EU_CPI IS NULL) AS failed_rows,
            (SELECT COUNT(*) FROM public.forex_data) AS total_rows,
            'Null values found in EU_CPI' AS message,
            CONCAT('Row positions: ', STRING_AGG(row_pos::text, ', ')) AS invalid_examples
        FROM null_positions
        HAVING (SELECT COUNT(*) FROM public.forex_data WHERE EU_CPI IS NULL) > 0
    

-- Test: not_null_US_TY10

        -- Test: Not null constraint on US_TY10

        

        WITH null_positions AS (
            SELECT ROW_NUMBER() OVER() AS row_pos
            FROM public.forex_data
            WHERE US_TY10 IS NULL
            LIMIT 10
        )
        SELECT
            'US_TY10' AS column_name,
            (SELECT COUNT(*) FROM public.forex_data WHERE US_TY10 IS NULL) AS failed_rows,
            (SELECT COUNT(*) FROM public.forex_data) AS total_rows,
            'Null values found in US_TY10' AS message,
            CONCAT('Row positions: ', STRING_AGG(row_pos::text, ', ')) AS invalid_examples
        FROM null_positions
        HAVING (SELECT COUNT(*) FROM public.forex_data WHERE US_TY10 IS NULL) > 0
    

-- Test: not_null_EU_TY10

        -- Test: Not null constraint on EU_TY10

        

        WITH null_positions AS (
            SELECT ROW_NUMBER() OVER() AS row_pos
            FROM public.forex_data
            WHERE EU_TY10 IS NULL
            LIMIT 10
        )
        SELECT
            'EU_TY10' AS column_name,
            (SELECT COUNT(*) FROM public.forex_data WHERE EU_TY10 IS NULL) AS failed_rows,
            (SELECT COUNT(*) FROM public.forex_data) AS total_rows,
            'Null values found in EU_TY10' AS message,
            CONCAT('Row positions: ', STRING_AGG(row_pos::text, ', ')) AS invalid_examples
        FROM null_positions
        HAVING (SELECT COUNT(*) FROM public.forex_data WHERE EU_TY10 IS NULL) > 0
    

-- Test: not_null_US_u

        -- Test: Not null constraint on US_u

        

        WITH null_positions AS (
            SELECT ROW_NUMBER() OVER() AS row_pos
            FROM public.forex_data
            WHERE US_u IS NULL
            LIMIT 10
        )
        SELECT
            'US_u' AS column_name,
            (SELECT COUNT(*) FROM public.forex_data WHERE US_u IS NULL) AS failed_rows,
            (SELECT COUNT(*) FROM public.forex_data) AS total_rows,
            'Null values found in US_u' AS message,
            CONCAT('Row positions: ', STRING_AGG(row_pos::text, ', ')) AS invalid_examples
        FROM null_positions
        HAVING (SELECT COUNT(*) FROM public.forex_data WHERE US_u IS NULL) > 0
    

