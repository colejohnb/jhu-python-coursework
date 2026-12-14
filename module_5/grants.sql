-- Run in module5 as the table owner after creating the login.
GRANT CONNECT ON DATABASE module5 TO module5_app;
GRANT USAGE ON SCHEMA public TO module5_app;
GRANT SELECT, INSERT ON TABLE public.applicants TO module5_app;
GRANT USAGE, SELECT ON SEQUENCE public.applicants_p_id_seq TO module5_app;
