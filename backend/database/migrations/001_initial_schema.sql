-- =============================================================================
-- FraudShield AI - Initial Supabase PostgreSQL Schema & Row Level Security
-- Run this in Supabase SQL Editor.
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- 1. Users profile table (synced from auth.users)
CREATE TABLE IF NOT EXISTS public.users (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email TEXT NOT NULL,
    display_name TEXT DEFAULT '',
    preferred_language TEXT DEFAULT 'en',
    retain_media_consent BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Incidents table
CREATE TABLE IF NOT EXISTS public.incidents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'monitoring', 'resolved', 'archived')),
    overall_risk INTEGER CHECK (overall_risk BETWEEN 0 AND 100),
    hook_risk INTEGER CHECK (hook_risk BETWEEN 0 AND 100),
    approach_risk INTEGER CHECK (approach_risk BETWEEN 0 AND 100),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. Analyses table
CREATE TABLE IF NOT EXISTS public.analyses (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    incident_id UUID REFERENCES public.incidents(id) ON DELETE SET NULL,
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    cycle_type TEXT NOT NULL CHECK (cycle_type IN ('hook', 'approach')),
    module_name TEXT NOT NULL,
    input_type TEXT NOT NULL,
    analysis_status TEXT NOT NULL CHECK (analysis_status IN ('completed', 'inconclusive', 'unavailable', 'failed')),
    risk_score INTEGER CHECK (risk_score BETWEEN 0 AND 100),
    explanation TEXT NOT NULL,
    raw_metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. Analysis Signals table
CREATE TABLE IF NOT EXISTS public.analysis_signals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    analysis_id UUID NOT NULL REFERENCES public.analyses(id) ON DELETE CASCADE,
    signal_name TEXT NOT NULL,
    evidence TEXT NOT NULL DEFAULT '',
    score DOUBLE PRECISION,
    confidence TEXT NOT NULL DEFAULT 'unknown',
    quality_status TEXT NOT NULL DEFAULT 'sufficient' CHECK (quality_status IN ('sufficient', 'degraded', 'insufficient', 'unavailable'))
);

-- 5. Trusted Contacts table
CREATE TABLE IF NOT EXISTS public.trusted_contacts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    contact_name TEXT NOT NULL,
    verification_method TEXT NOT NULL,
    consent_status TEXT NOT NULL DEFAULT 'pending' CHECK (consent_status IN ('pending', 'verified', 'revoked')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 6. Security Events table
CREATE TABLE IF NOT EXISTS public.security_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    incident_id UUID REFERENCES public.incidents(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    event_type TEXT NOT NULL,
    description TEXT NOT NULL,
    timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_incidents_user_created ON public.incidents(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_analyses_user_created ON public.analyses(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_analyses_incident ON public.analyses(incident_id, created_at ASC);
CREATE INDEX IF NOT EXISTS idx_signals_analysis ON public.analysis_signals(analysis_id);
CREATE INDEX IF NOT EXISTS idx_trusted_contacts_user ON public.trusted_contacts(user_id);
CREATE INDEX IF NOT EXISTS idx_security_events_incident ON public.security_events(incident_id, timestamp ASC);

-- Auto-create public.users row when a user signs up via Supabase Auth
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER SET search_path = public
AS $$
BEGIN
    INSERT INTO public.users (id, email, display_name)
    VALUES (
        NEW.id,
        COALESCE(NEW.email, ''),
        COALESCE(NEW.raw_user_meta_data->>'display_name', '')
    )
    ON CONFLICT (id) DO NOTHING;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

-- =============================================================================
-- Row Level Security (RLS) Policies
-- =============================================================================
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.incidents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.analyses ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.analysis_signals ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.trusted_contacts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.security_events ENABLE ROW LEVEL SECURITY;

-- users
CREATE POLICY "Users read own profile" ON public.users
    FOR SELECT USING (auth.uid() = id);
CREATE POLICY "Users update own profile" ON public.users
    FOR UPDATE USING (auth.uid() = id) WITH CHECK (auth.uid() = id);
CREATE POLICY "Users insert own profile" ON public.users
    FOR INSERT WITH CHECK (auth.uid() = id);

-- incidents
CREATE POLICY "Users manage own incidents" ON public.incidents
    FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- analyses
CREATE POLICY "Users manage own analyses" ON public.analyses
    FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- analysis_signals (scoped through parent analysis ownership)
CREATE POLICY "Users manage signals of own analyses" ON public.analysis_signals
    FOR ALL
    USING (
        EXISTS (
            SELECT 1 FROM public.analyses a
            WHERE a.id = analysis_signals.analysis_id AND a.user_id = auth.uid()
        )
    )
    WITH CHECK (
        EXISTS (
            SELECT 1 FROM public.analyses a
            WHERE a.id = analysis_signals.analysis_id AND a.user_id = auth.uid()
        )
    );

-- trusted_contacts
CREATE POLICY "Users manage own trusted contacts" ON public.trusted_contacts
    FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- security_events
CREATE POLICY "Users manage own security events" ON public.security_events
    FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
