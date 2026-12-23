from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from app import db
from datetime import date, datetime

import json as _json
import re as _re
import uuid as _uuid

BUILTIN_BILAN_QUESTION_KEYS = (
    'hunger', 'fatigue', 'energy_crash', 'energy_crash_time',
    'exercise_difficulty', 'other',
)

DEFAULT_BILAN_NOTE_QUESTIONS = [
    {'key': 'hunger', 'label': 'Sensation de faim', 'enabled': True, 'builtin': True},
    {'key': 'fatigue', 'label': 'Fatigue', 'enabled': True, 'builtin': True},
    {'key': 'energy_crash', 'label': 'Coup de barre', 'enabled': True, 'builtin': True},
    {'key': 'energy_crash_time', 'label': 'Heure du coup de barre', 'enabled': True, 'builtin': True},
    {'key': 'exercise_difficulty', 'label': 'Difficulté sur un exo', 'enabled': True, 'builtin': True},
    {'key': 'other', 'label': 'Autre', 'enabled': True, 'builtin': True},
]

_BILAN_DEFAULT_LABELS = {q['key']: q['label'] for q in DEFAULT_BILAN_NOTE_QUESTIONS}
MAX_BILAN_NOTE_QUESTIONS = 12


def resolve_bilan_note_questions(raw):
    """Liste persistée, ou [] si jamais configuré (pas de questions par défaut)."""
    if not raw:
        return []
    try:
        data = _json.loads(raw) if isinstance(raw, str) else raw
    except Exception:
        return []
    if not isinstance(data, list):
        return []
    if not data:
        return []
    try:
        return normalize_bilan_note_questions(data)
    except ValueError:
        return []


def normalize_bilan_note_questions(questions):
    if not isinstance(questions, list):
        raise ValueError('questions doit être une liste')
    if len(questions) > MAX_BILAN_NOTE_QUESTIONS:
        raise ValueError(f'Maximum {MAX_BILAN_NOTE_QUESTIONS} questions')
    out = []
    seen = set()
    for item in questions:
        if not isinstance(item, dict):
            continue
        label = str(item.get('label') or '').strip()[:80]
        if not label:
            continue
        raw_key = str(item.get('key') or '').strip().lower()
        builtin = raw_key in BUILTIN_BILAN_QUESTION_KEYS
        if builtin:
            key = raw_key
        else:
            if _re.fullmatch(r'custom_[a-z0-9]{6,16}', raw_key):
                key = raw_key
            else:
                key = f'custom_{_uuid.uuid4().hex[:8]}'
            builtin = False
        if key in seen:
            continue
        enabled = item.get('enabled', True)
        if isinstance(enabled, str):
            enabled = enabled.lower() in ('1', 'true', 'yes', 'on')
        else:
            enabled = bool(enabled)
        out.append({
            'key': key,
            'label': label if not builtin else (label or _BILAN_DEFAULT_LABELS.get(key, key)),
            'enabled': enabled,
            'builtin': builtin,
        })
        seen.add(key)
    if len(out) > MAX_BILAN_NOTE_QUESTIONS:
        raise ValueError(f'Maximum {MAX_BILAN_NOTE_QUESTIONS} questions')
    if out and not any(q['enabled'] for q in out):
        raise ValueError('Au moins une question doit être active')
    return out



class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    # Pseudo / login legacy (peut être un email pour les nouveaux athlètes)
    username = db.Column(db.String(255), unique=True, nullable=False)
    # Email unique (nullable pour comptes legacy sans mail)
    email = db.Column(db.String(255), unique=True, nullable=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    # 'athlete' | 'coach' | 'admin'
    role = db.Column(db.String(16), nullable=False, default='athlete')
    display_name = db.Column(db.String(128), nullable=True)
    # Athlete → coach associé (null = sans coach)
    coach_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True, index=True)
    coach_associated_at = db.Column(db.DateTime, nullable=True)
    # Coach only: 0=1 athlète (défaut), 1=3, 2=6, 3=illimité
    subscription_tier = db.Column(db.Integer, nullable=False, default=0)
    # Athlete: unlocks Stats + Easy Bilan (Indépendant)
    independent_module = db.Column(db.Boolean, nullable=False, default=False)
    # Athlete: jour de bilan hebdo choisi par le coach (0=lundi … 6=dimanche)
    bilan_weekday = db.Column(db.Integer, nullable=True)
    # Athlete: questions du mot de bilan (JSON). null = template par défaut.
    bilan_note_questions = db.Column(db.Text, nullable=True)
    # Athlete de démonstration : ne compte pas dans le quota du coach, supprimable
    is_demo = db.Column(db.Boolean, nullable=False, default=False)
    # Coach : date de création de son athlète démo (empêche de le recréer après suppression)
    demo_seeded_at = db.Column(db.DateTime, nullable=True)
    # Coach profile (carte de visite / recherche)
    first_name = db.Column(db.String(64), nullable=True)
    last_name = db.Column(db.String(64), nullable=True)
    specialty = db.Column(db.String(128), nullable=True)
    partner_brand = db.Column(db.String(128), nullable=True)
    athlete_types = db.Column(db.String(255), nullable=True)
    city = db.Column(db.String(128), nullable=True)
    lat = db.Column(db.Float, nullable=True)
    lng = db.Column(db.Float, nullable=True)
    contact_channel = db.Column(db.String(32), nullable=True)  # phone|whatsapp|email|instagram|other
    contact_value = db.Column(db.String(255), nullable=True)
    profile_completed_at = db.Column(db.DateTime, nullable=True)
    # YouTube OAuth (coach) — refresh token jamais exposé dans to_dict
    youtube_refresh_token = db.Column(db.Text, nullable=True)
    youtube_channel_id = db.Column(db.String(128), nullable=True)
    youtube_channel_title = db.Column(db.String(255), nullable=True)
    youtube_connected_at = db.Column(db.DateTime, nullable=True)
    # Withings OAuth (athlète) — tokens jamais exposés dans to_dict
    withings_refresh_token = db.Column(db.Text, nullable=True)
    withings_userid = db.Column(db.String(64), nullable=True)
    withings_connected_at = db.Column(db.DateTime, nullable=True)
    # Préférences sync santé (JSON) : weight / steps / sleep_hours / nutrition
    health_sync_prefs = db.Column(db.Text, nullable=True)
    # Email vérifié (inscription) — les comptes existants sont backfillés confirmés
    email_confirmed_at = db.Column(db.DateTime, nullable=True)
    # Métabolisme (athlète Indépendant)
    sex = db.Column(db.String(8), nullable=True)
    height_cm = db.Column(db.Float, nullable=True)
    birth_date = db.Column(db.Date, nullable=True)
    profile_weight_kg = db.Column(db.Float, nullable=True)
    body_fat_pct = db.Column(db.Float, nullable=True)
    activity_level = db.Column(db.String(32), nullable=True)
    metabolic_tendency = db.Column(db.String(32), nullable=True)
    bmr_override = db.Column(db.Integer, nullable=True)
    tdee_override = db.Column(db.Integer, nullable=True)
    energy_goal = db.Column(db.String(16), nullable=True)
    energy_goal_delta = db.Column(db.Integer, nullable=True)
    energy_balance_start_date = db.Column(db.Date, nullable=True)
    # Photo de profil (athlète & coach) — URL relative /api/media/avatars/…
    avatar_url = db.Column(db.String(512), nullable=True)
    # Logo marque / salle (coach) — même stockage avatars
    logo_url = db.Column(db.String(512), nullable=True)
    # Crédits import IA (athlète) — débité à l'enregistrement d'un import
    program_ai_credits = db.Column(db.Integer, nullable=False, default=1)
    meal_ai_credits = db.Column(db.Integer, nullable=False, default=1)

    coach = db.relationship('User', remote_side=[id], foreign_keys=[coach_id], backref='athletes')

    SUBSCRIPTION_LIMITS = {0: 0, 1: 3, 2: 10, 3: None}  # 0 = pas d'athlète sans abo payant ; None = illimité

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def athlete_limit(self):
        """Nombre max d'athlètes pour un coach (None = illimité)."""
        return self.SUBSCRIPTION_LIMITS.get(int(self.subscription_tier or 0), 0)

    def get_bilan_note_questions(self, *, enabled_only=False):
        qs = resolve_bilan_note_questions(self.bilan_note_questions)
        if enabled_only:
            qs = [q for q in qs if q.get('enabled')]
        return qs

    def set_bilan_note_questions(self, questions):
        if questions is None:
            self.bilan_note_questions = None
            return []
        normalized = normalize_bilan_note_questions(questions)
        if not normalized:
            self.bilan_note_questions = None
            return []
        self.bilan_note_questions = _json.dumps(normalized, ensure_ascii=False)
        return normalized


    DEFAULT_HEALTH_SYNC_PREFS = {
        'weight': True,
        'steps': True,
        'sleep_hours': True,
        'nutrition': True,
    }

    def get_health_sync_prefs(self):
        """Toggles athlète : quoi importer depuis Health hub / Withings."""
        base = dict(self.DEFAULT_HEALTH_SYNC_PREFS)
        raw = self.health_sync_prefs
        if not raw:
            return base
        try:
            parsed = _json.loads(raw) if isinstance(raw, str) else raw
        except Exception:
            return base
        if not isinstance(parsed, dict):
            return base
        for key in base:
            if key in parsed:
                base[key] = bool(parsed[key])
        return base

    def set_health_sync_prefs(self, prefs):
        current = self.get_health_sync_prefs()
        if isinstance(prefs, dict):
            for key in current:
                if key in prefs:
                    current[key] = bool(prefs[key])
        self.health_sync_prefs = _json.dumps(current, ensure_ascii=False)
        return current

    def to_dict(self):
        from app.exercise_media import public_absolute_url
        data = {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'email_confirmed': bool(self.email_confirmed_at) if not self.is_demo else True,
            'role': self.role,
            'display_name': self.display_name or self.username,
            'avatar_url': public_absolute_url(self.avatar_url),
            'logo_url': public_absolute_url(self.logo_url) if self.role in ('coach', 'admin') else None,
            'coach_id': self.coach_id,
            'coach_associated_at': self.coach_associated_at.isoformat() if self.coach_associated_at else None,
            'subscription_tier': int(self.subscription_tier or 0) if self.role in ('coach', 'admin') else None,
            'athlete_limit': self.athlete_limit() if self.role == 'coach' else None,
            'independent_module': bool(self.independent_module) if self.role == 'athlete' else False,
            'bilan_weekday': int(self.bilan_weekday) if self.role == 'athlete' and self.bilan_weekday is not None else None,
            'is_demo': bool(self.is_demo) if self.role == 'athlete' else False,
        }
        if self.role == 'athlete':
            data['bilan_note_questions'] = self.get_bilan_note_questions()
            data['program_ai_credits'] = int(self.program_ai_credits or 0)
            data['meal_ai_credits'] = int(self.meal_ai_credits or 0)
            data['health_sync_prefs'] = self.get_health_sync_prefs()
            data['withings_connected'] = bool(self.withings_refresh_token)
            data['sex'] = self.sex
            data['height_cm'] = self.height_cm
            data['birth_date'] = self.birth_date.isoformat() if self.birth_date else None
            data['profile_weight_kg'] = self.profile_weight_kg
            data['body_fat_pct'] = self.body_fat_pct
            data['activity_level'] = self.activity_level
            data['metabolic_tendency'] = self.metabolic_tendency
            data['bmr_override'] = self.bmr_override
            data['tdee_override'] = self.tdee_override
            data['energy_goal'] = self.energy_goal
            data['energy_goal_delta'] = self.energy_goal_delta
            data['energy_balance_start_date'] = (
                self.energy_balance_start_date.isoformat() if self.energy_balance_start_date else None
            )
        if self.role == 'athlete' and self.coach_id and self.coach:
            data['coach_name'] = self.coach.display_name or self.coach.username
        if self.role in ('coach', 'admin'):
            data.update(self.coach_profile_public_dict())
            data['youtube_connected'] = bool(self.youtube_refresh_token)
            data['youtube_channel_title'] = self.youtube_channel_title
        return data

    def coach_profile_is_complete(self):
        if self.role not in ('coach', 'admin'):
            return False
        return bool(
            (self.first_name or '').strip()
            and (self.last_name or '').strip()
            and (self.specialty or '').strip()
            and (self.city or '').strip()
            and self.lat is not None
            and self.lng is not None
            and (self.contact_channel or '').strip()
            and (self.contact_value or '').strip()
        )

    def coach_profile_public_dict(self):
        """Champs visibles en recherche (sans contact en clair)."""
        from app.exercise_media import public_absolute_url
        complete = self.coach_profile_is_complete()
        return {
            'first_name': self.first_name,
            'last_name': self.last_name,
            'specialty': self.specialty,
            'partner_brand': self.partner_brand,
            'athlete_types': self.athlete_types,
            'city': self.city,
            'lat': self.lat,
            'lng': self.lng,
            'contact_channel': self.contact_channel,
            'avatar_url': public_absolute_url(self.avatar_url),
            'logo_url': public_absolute_url(self.logo_url),
            'profile_complete': complete,
            'profile_completed_at': self.profile_completed_at.isoformat() if self.profile_completed_at else None,
        }

    def coach_profile_dict(self, *, reveal_contact=False):
        data = self.coach_profile_public_dict()
        data['public_fields'] = [
            'first_name', 'last_name', 'specialty', 'partner_brand',
            'athlete_types', 'city', 'contact_channel',
        ]
        data['private_until_linked'] = ['contact_value']
        if reveal_contact:
            data['contact_value'] = self.contact_value
            data['contact_masked'] = False
        else:
            raw = (self.contact_value or '').strip()
            data['contact_value'] = ('•' * min(max(len(raw), 4), 12)) if raw else None
            data['contact_masked'] = True
        return data

    def __repr__(self):
        return f'<User {self.username} ({self.role})>'


class CoachingInvitation(db.Model):
    """Invitation coach↔athlète (pending jusqu'à accept/refuse)."""
    __tablename__ = 'coaching_invitation'
    id = db.Column(db.Integer, primary_key=True)
    coach_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    athlete_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    status = db.Column(db.String(16), nullable=False, default='pending')  # pending|accepted|refused
    # coach_to_athlete (défaut legacy) | athlete_to_coach
    direction = db.Column(db.String(32), nullable=False, default='coach_to_athlete')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    coach = db.relationship('User', foreign_keys=[coach_id])
    athlete = db.relationship('User', foreign_keys=[athlete_id])

    __table_args__ = (
        db.Index('idx_invitation_athlete_status', 'athlete_id', 'status'),
    )

    def to_dict(self):
        return {
            'id': self.id,
            'coach_id': self.coach_id,
            'athlete_id': self.athlete_id,
            'status': self.status,
            'direction': self.direction or 'coach_to_athlete',
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'coach_name': (self.coach.display_name or self.coach.username) if self.coach else None,
            'athlete_name': (self.athlete.display_name or self.athlete.username) if self.athlete else None,
            'athlete_username': self.athlete.username if self.athlete else None,
        }


class Role(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)

    def __repr__(self):
        return f'<Role {self.name}>'

class Availability(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, index=True)
    location = db.Column(db.String(128), nullable=False, default='boutique biotech merignac')
    timeslot = db.Column(db.String(16), nullable=False, default='morning')  # 'morning' / 'afternoon' / 'day'
    available = db.Column(db.Boolean, nullable=False, default=True)

    __table_args__ = (
        db.UniqueConstraint('date', 'location', 'timeslot', name='uq_date_location_timeslot'),
    )

    def to_dict(self):
        return {
            'id': self.id,
            'date': self.date.isoformat(),
            'location': self.location,
            'timeslot': self.timeslot,
            'available': bool(self.available)
        }

class Program(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)
    athlete_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True, index=True)
    coach_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=False)
    is_template = db.Column(db.Boolean, nullable=False, default=False)
    library_source_id = db.Column(db.Integer, nullable=True, index=True)
    library_day = db.Column(db.Date, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, onupdate=datetime.utcnow)

    athlete = db.relationship('User', foreign_keys=[athlete_id], backref='programs_as_athlete')
    coach = db.relationship('User', foreign_keys=[coach_id], backref='programs_as_coach')
    sessions = db.relationship('ProgramSession', backref='program', cascade='all, delete-orphan', order_by='ProgramSession.day_of_week')

    def to_dict(self, with_sessions=False):
        data = {
            'id': self.id,
            'name': self.name,
            'athlete_id': self.athlete_id,
            'coach_id': self.coach_id,
            'is_active': bool(self.is_active),
            'is_template': bool(self.is_template),
            'library_source_id': self.library_source_id,
            'library_day': self.library_day.isoformat() if self.library_day else None,
        }
        if with_sessions:
            data['sessions'] = [s.to_dict() for s in self.sessions]
        return data

    def __repr__(self):
        return f'<Program {self.name} for {self.athlete_id}>'

class ProgramSession(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    program_id = db.Column(db.Integer, db.ForeignKey('program.id'), nullable=False)
    day_of_week = db.Column(db.Integer, nullable=False)  # 0 = Monday .. 6 = Sunday
    session_name = db.Column(db.String(128), nullable=True)
    exercises = db.relationship('ExerciseEntry', backref='session', cascade='all, delete-orphan', order_by='ExerciseEntry.position')

    __table_args__ = (
        db.UniqueConstraint('program_id', 'day_of_week', name='uq_program_day'),
    )

    def to_dict(self, with_exercises=True):
        data = {
            'id': self.id,
            'program_id': self.program_id,
            'day_of_week': self.day_of_week,
            'session_name': self.session_name,
        }
        if with_exercises:
            data['exercises'] = [e.to_dict() for e in self.exercises]
        return data

    def __repr__(self):
        return f'<ProgramSession {self.program_id} day {self.day_of_week}>'

class ExerciseEntry(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey('program_session.id'), nullable=False)
    position = db.Column(db.Integer, nullable=False, default=0)  # order in session
    name = db.Column(db.String(192), nullable=False)
    sets = db.Column(db.Integer, nullable=True)
    reps = db.Column(db.String(64), nullable=True)        # ex: "8-12"
    rest = db.Column(db.String(64), nullable=True)        # ex: "long", "60s"
    rir = db.Column(db.String(32), nullable=True)
    intensification = db.Column(db.String(64), nullable=True)
    muscle = db.Column(db.String(64), nullable=True)
    remark = db.Column(db.Text, nullable=True)
    series_description = db.Column(db.Text, nullable=True)  # ex: "S1: 8 reps 100kg\nS2: 6 reps 120kg\nS3: 4 reps 140kg"
    main_series = db.Column(db.Integer, nullable=True)  # numéro de la série principale (1, 2, 3, etc.)

    def __repr__(self):
        return f'<Exercise {self.name} ({self.session_id})>'
    
    def get_series_list(self):
        """Parse series_description and return list of series"""
        if not self.series_description:
            return []
        lines = self.series_description.strip().split('\n')
        series = []
        for i, line in enumerate(lines, 1):
            series.append({
                'number': i,
                'description': line.strip(),
                'text': f'Série {i}: {line.strip()}',
                'is_main': i == self.main_series
            })
        return series
    
    @property
    def series_count(self):
        """Return number of series"""
        return len(self.get_series_list())

    def to_dict(self):
        return {
            'id': self.id,
            'session_id': self.session_id,
            'position': self.position,
            'name': self.name,
            'sets': self.sets,
            'reps': self.reps,
            'rest': self.rest,
            'rir': self.rir,
            'intensification': self.intensification,
            'muscle': self.muscle,
            'remark': self.remark,
            'series_description': self.series_description,
            'main_series': self.main_series,
            'series': self.get_series_list(),
        }

class JournalEntry(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    athlete_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    entry_date = db.Column(db.Date, nullable=False, index=True)

    # types forcés
    weight = db.Column(db.Float, nullable=True)         # float
    protein = db.Column(db.Integer, nullable=True)      # int
    carbs = db.Column(db.Integer, nullable=True)        # int
    fats = db.Column(db.Integer, nullable=True)         # int
    kcals = db.Column(db.Integer, nullable=True)        # int
    water_ml = db.Column(db.Float, nullable=True)       # float
    steps = db.Column(db.Integer, nullable=True)        # int
    sleep_hours = db.Column(db.Float, nullable=True)    # float

    digestion = db.Column(db.String(128), nullable=True)     # free text
    energy = db.Column(db.Integer, nullable=True)            # int 0-10
    stress = db.Column(db.Integer, nullable=True)            # int 0-10
    hunger = db.Column(db.Integer, nullable=True)            # int 0-10
    food_quality = db.Column(db.String(64), nullable=True)   # keep string (or change to int if desired)

    menstrual_cycle = db.Column(db.String(64), nullable=True) # values constrained in form
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    athlete = db.relationship('User', backref='journal_entries')

    __table_args__ = (
        db.Index('idx_journal_athlete_date', 'athlete_id', 'entry_date'),
    )

    def __repr__(self):
        return f'<JournalEntry {self.athlete_id} {self.entry_date}>'

    def to_dict(self):
        return {
            'id': self.id,
            'athlete_id': self.athlete_id,
            'entry_date': self.entry_date.isoformat(),
            'weight': self.weight,
            'protein': self.protein,
            'carbs': self.carbs,
            'fats': self.fats,
            'kcals': self.kcals,
            'water_ml': self.water_ml,
            'steps': self.steps,
            'sleep_hours': self.sleep_hours,
            'digestion': self.digestion,
            'energy': self.energy,
            'stress': self.stress,
            'hunger': self.hunger,
            'food_quality': self.food_quality,
            'menstrual_cycle': self.menstrual_cycle,
        }

class PerformanceEntry(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    athlete_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    entry_date = db.Column(db.Date, nullable=False, index=True)
    program_session_id = db.Column(db.Integer, db.ForeignKey('program_session.id'), nullable=True)
    exercise = db.Column(db.String(192), nullable=False)
    series_number = db.Column(db.Integer, nullable=True)  # numéro de la série (1, 2, 3, etc.)
    reps = db.Column(db.Float, nullable=True)  # now float (ex: 6.5)
    load = db.Column(db.Float, nullable=True)  # poids
    rpe = db.Column(db.Integer, nullable=True)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    athlete = db.relationship('User', backref='performance_entries')
    program_session = db.relationship('ProgramSession', backref='performance_entries', foreign_keys=[program_session_id])

    __table_args__ = (
        db.Index('idx_perf_athlete_date', 'athlete_id', 'entry_date'),
        db.Index('idx_perf_athlete_exercise_date', 'athlete_id', 'exercise', 'entry_date'),
    )

    def __repr__(self):
        return f'<PerformanceEntry {self.exercise} series {self.series_number} on {self.entry_date}>'

    def to_dict(self):
        return {
            'id': self.id,
            'athlete_id': self.athlete_id,
            'entry_date': self.entry_date.isoformat(),
            'program_session_id': self.program_session_id,
            'exercise': self.exercise,
            'series_number': self.series_number,
            'reps': self.reps,
            'load': self.load,
            'rpe': self.rpe,
            'notes': self.notes,
        }

def create_default_admin():
    """
    Crée un utilisateur admin/admin si aucun 'admin' n'existe.
    Appeler depuis create_app() avec le contexte d'application actif.
    """
    if not User.query.filter_by(username='admin').first():
        u = User(username='admin', role='coach')
        u.set_password('admin')
        db.session.add(u)
        db.session.commit()


# Muscles groups disponibles
MUSCLE_GROUPS = [
    'ABDOS',
    'ADDUCTEUR',
    'AVANT-BRAS',
    'BICEPS',
    'DOS',
    'EPAULES',
    'FESSIERS',
    'ISCHIO',
    'LEGS',
    'MOLLET',
    'PEC',
    'QUAD',
    'TRICEPS',
]


class Exercise(db.Model):
    """Banque d'exercices"""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(192), nullable=False, unique=True)
    muscle_group = db.Column(db.String(64), nullable=False)  # Une des valeurs de MUSCLE_GROUPS
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, onupdate=datetime.utcnow)
    # Médias (pack open-source + propositions coach)
    animation_slug = db.Column(db.String(128), nullable=True)
    youtube_url = db.Column(db.String(512), nullable=True)
    custom_gif_url = db.Column(db.String(512), nullable=True)
    machine_brand = db.Column(db.String(64), nullable=True)
    machine_image_key = db.Column(db.String(256), nullable=True)
    # none | personal | pending | approved
    media_status = db.Column(db.String(16), nullable=False, default='none')

    owner = db.relationship('User', foreign_keys=[owner_id])

    def __repr__(self):
        return f'<Exercise {self.name} ({self.muscle_group})>'
    
    def to_dict(self):
        from app.machine_catalog import machine_image_public_url
        return {
            'id': self.id,
            'name': self.name,
            'muscle_group': self.muscle_group,
            'owner_id': self.owner_id,
            'is_personal': self.owner_id is not None,
            'animation_slug': self.animation_slug,
            'youtube_url': self.youtube_url,
            'custom_gif_url': self.custom_gif_url,
            'machine_brand': self.machine_brand,
            'machine_image_key': self.machine_image_key,
            'machine_image_url': machine_image_public_url(self.machine_image_key) if self.machine_image_key else None,
            'media_status': self.media_status or 'none',
            'has_media': bool(self.animation_slug or self.youtube_url or self.custom_gif_url),
        }

class Food(db.Model):
    """Banque d'aliments"""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(192), nullable=False, unique=True)
    brand = db.Column(db.String(100), nullable=True)
    kcal = db.Column(db.Float, nullable=False)
    proteins = db.Column(db.Float)
    lipids = db.Column(db.Float)
    saturated_fats = db.Column(db.Float)
    carbs = db.Column(db.Float, nullable=False)
    simple_sugars = db.Column(db.Float)
    fiber = db.Column(db.Float)
    salt = db.Column(db.Float)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True, index=True)
    # Code aliment table Ciqual ANSES (import open data Etalab 2.0)
    ciqual_code = db.Column(db.String(32), nullable=True, unique=True, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, onupdate=datetime.utcnow)

    owner = db.relationship('User', foreign_keys=[owner_id])

    def __repr__(self):
        return f'<Food {self.name} ({self.kcal} kcal)>'
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'brand': self.brand,
            'kcal': self.kcal,
            'proteins': self.proteins,
            'lipids': self.lipids,
            'saturated_fats': self.saturated_fats,
            'carbs': self.carbs,
            'simple_sugars': self.simple_sugars,
            'fiber': self.fiber,
            'salt': self.salt,
            'owner_id': self.owner_id,
            'is_personal': self.owner_id is not None,
            'ciqual_code': self.ciqual_code,
        }


class BankChangeRequest(db.Model):
    """Demande de modification d'une entrée commune (exercice / aliment)."""
    __tablename__ = 'bank_change_request'
    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(16), nullable=False)  # exercise | food
    target_id = db.Column(db.Integer, nullable=False, index=True)
    requester_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    payload = db.Column(db.Text, nullable=False, default='{}')
    message = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(16), nullable=False, default='pending')  # pending|approved|rejected
    reviewed_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    admin_note = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    requester = db.relationship('User', foreign_keys=[requester_id])
    reviewer = db.relationship('User', foreign_keys=[reviewed_by_id])

    def to_dict(self, with_target=False):
        import json
        try:
            payload = json.loads(self.payload or '{}')
        except (TypeError, ValueError):
            payload = {}
        data = {
            'id': self.id,
            'kind': self.kind,
            'target_id': self.target_id,
            'requester_id': self.requester_id,
            'requester_name': (
                (self.requester.display_name or self.requester.username) if self.requester else None
            ),
            'payload': payload,
            'message': self.message,
            'status': self.status,
            'reviewed_by_id': self.reviewed_by_id,
            'reviewed_at': self.reviewed_at.isoformat() if self.reviewed_at else None,
            'admin_note': self.admin_note,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }
        if with_target:
            if self.kind == 'exercise':
                ex = Exercise.query.get(self.target_id)
                data['target'] = ex.to_dict() if ex else None
            elif self.kind == 'food':
                food = Food.query.get(self.target_id)
                data['target'] = food.to_dict() if food else None
        return data


class MealPlan(db.Model):
    """Plan alimentaire pour un athlète"""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)
    athlete_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True, index=True)
    coach_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=False)
    is_template = db.Column(db.Boolean, nullable=False, default=False)
    library_source_id = db.Column(db.Integer, nullable=True, index=True)
    library_day = db.Column(db.Date, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    meal_time_1 = db.Column(db.String(5), nullable=True)  # e.g. "08:00"
    meal_time_2 = db.Column(db.String(5), nullable=True)
    meal_time_3 = db.Column(db.String(5), nullable=True)
    meal_time_4 = db.Column(db.String(5), nullable=True)
    meal_time_5 = db.Column(db.String(5), nullable=True)
    meal_time_6 = db.Column(db.String(5), nullable=True)
    meal_label_1 = db.Column(db.String(100), nullable=True)
    meal_label_2 = db.Column(db.String(100), nullable=True)
    meal_label_3 = db.Column(db.String(100), nullable=True)
    meal_label_4 = db.Column(db.String(100), nullable=True)
    meal_label_5 = db.Column(db.String(100), nullable=True)
    meal_label_6 = db.Column(db.String(100), nullable=True)
    meal_count = db.Column(db.Integer, default=6, nullable=True)  # nb de repas actifs (1-6)

    athlete = db.relationship('User', foreign_keys=[athlete_id], backref='meal_plans_as_athlete')
    coach = db.relationship('User', foreign_keys=[coach_id], backref='meal_plans_as_coach')
    meals = db.relationship('MealEntry', backref='meal_plan', cascade='all, delete-orphan', order_by='MealEntry.meal_number')
    meal_equivalent_options = db.relationship(
        'MealEquivalentOption',
        backref='meal_plan',
        cascade='all, delete-orphan',
        lazy='selectin',
        order_by='MealEquivalentOption.meal_number, MealEquivalentOption.position',
    )

    def __repr__(self):
        return f'<MealPlan {self.name} for {self.athlete_id}>'
    
    def get_daily_totals(self):
        """Calcule les totaux journaliers"""
        totals = {
            'kcals': 0, 'proteins': 0, 'lipids': 0, 'carbs': 0,
            'saturated_fats': 0, 'simple_sugars': 0, 'fiber': 0, 'salt': 0
        }
        
        for meal in self.meals:
            if meal.food:
                quantity_factor = (meal.quantity or 100) / 100.0
                totals['kcals'] += (meal.food.kcal or 0) * quantity_factor
                totals['proteins'] += (meal.food.proteins or 0) * quantity_factor
                totals['lipids'] += (meal.food.lipids or 0) * quantity_factor
                totals['carbs'] += (meal.food.carbs or 0) * quantity_factor
                totals['saturated_fats'] += (meal.food.saturated_fats or 0) * quantity_factor
                totals['simple_sugars'] += (meal.food.simple_sugars or 0) * quantity_factor
                totals['fiber'] += (meal.food.fiber or 0) * quantity_factor
                totals['salt'] += (meal.food.salt or 0) * quantity_factor
        
        return totals

    def to_dict(self, with_meals=True):
        totals = self.get_daily_totals()
        data = {
            'id': self.id,
            'name': self.name,
            'athlete_id': self.athlete_id,
            'coach_id': self.coach_id,
            'is_active': bool(self.is_active),
            'is_template': bool(self.is_template),
            'library_source_id': self.library_source_id,
            'library_day': self.library_day.isoformat() if self.library_day else None,
            'meal_count': self.meal_count or 6,
            'meal_times': [getattr(self, f'meal_time_{i}') for i in range(1, 7)],
            'meal_labels': [getattr(self, f'meal_label_{i}') for i in range(1, 7)],
            'totals': {
                'kcals': totals['kcals'],
                'proteins': totals['proteins'],
                'lipids': totals['lipids'],
                'carbs': totals['carbs'],
            },
        }
        if with_meals:
            meals_by_number = {}
            for m in self.meals:
                meals_by_number.setdefault(m.meal_number, []).append(m.to_dict())
            data['meals_by_number'] = meals_by_number
            meal_equivalents_by_number = {}
            try:
                opts = self.meal_equivalent_options or []
            except Exception:
                opts = []
            for opt in opts:
                meal_equivalents_by_number.setdefault(opt.meal_number, []).append(opt.to_dict())
            data['meal_equivalents_by_number'] = meal_equivalents_by_number
        return data


class MealEntry(db.Model):
    """Entrée aliment dans un plan alimentaire"""
    id = db.Column(db.Integer, primary_key=True)
    meal_plan_id = db.Column(db.Integer, db.ForeignKey('meal_plan.id'), nullable=False)
    food_id = db.Column(db.Integer, db.ForeignKey('food.id'), nullable=False)
    meal_number = db.Column(db.Integer, nullable=False)  # 1-6 pour Repas 1-6
    quantity = db.Column(db.Float, default=100)  # en grammes
    position = db.Column(db.Integer, default=0)  # ordre dans le repas
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    food = db.relationship('Food', backref='meal_entries')
    equivalents = db.relationship(
        'MealEntryEquivalent',
        back_populates='meal_entry',
        cascade='all, delete-orphan',
        lazy='joined',
    )

    __table_args__ = (
        db.UniqueConstraint('meal_plan_id', 'food_id', 'meal_number', 'position', name='uq_meal_entry'),
    )

    def __repr__(self):
        return f'<MealEntry {self.food.name} ({self.quantity}g) Meal {self.meal_number}>'
    
    def to_dict(self):
        quantity_factor = (self.quantity or 100) / 100.0
        return {
            'id': self.id,
            'food_id': self.food_id,
            'food_name': self.food.name if self.food else '',
            'meal_number': self.meal_number,
            'quantity': self.quantity,
            'kcals': (self.food.kcal or 0) * quantity_factor if self.food else 0,
            'proteins': (self.food.proteins or 0) * quantity_factor if self.food else 0,
            'lipids': (self.food.lipids or 0) * quantity_factor if self.food else 0,
            'carbs': (self.food.carbs or 0) * quantity_factor if self.food else 0,
            'equivalents': [eq.to_dict() for eq in (self.equivalents or [])],
        }


class MealEntryEquivalent(db.Model):
    """Aliment de substitution accepté pour une entrée de repas."""
    __tablename__ = 'meal_entry_equivalent'
    id = db.Column(db.Integer, primary_key=True)
    meal_entry_id = db.Column(
        db.Integer, db.ForeignKey('meal_entry.id', ondelete='CASCADE'), nullable=False, index=True,
    )
    food_id = db.Column(db.Integer, db.ForeignKey('food.id'), nullable=False)
    quantity = db.Column(db.Float, nullable=False, default=100)

    food = db.relationship('Food')
    meal_entry = db.relationship('MealEntry', back_populates='equivalents')

    __table_args__ = (
        db.UniqueConstraint('meal_entry_id', 'food_id', name='uq_meal_entry_equiv'),
    )

    def to_dict(self):
        factor = (self.quantity or 100) / 100.0
        return {
            'food_id': self.food_id,
            'food_name': self.food.name if self.food else '',
            'quantity': self.quantity,
            'kcals': (self.food.kcal or 0) * factor if self.food else 0,
            'proteins': (self.food.proteins or 0) * factor if self.food else 0,
            'lipids': (self.food.lipids or 0) * factor if self.food else 0,
            'carbs': (self.food.carbs or 0) * factor if self.food else 0,
        }


class MealEquivalentOption(db.Model):
    """Repas de substitution (plusieurs aliments) pour un créneau du plan."""
    __tablename__ = 'meal_equivalent_option'
    id = db.Column(db.Integer, primary_key=True)
    meal_plan_id = db.Column(
        db.Integer, db.ForeignKey('meal_plan.id', ondelete='CASCADE'), nullable=False, index=True,
    )
    meal_number = db.Column(db.Integer, nullable=False, index=True)
    label = db.Column(db.String(160), nullable=True)
    position = db.Column(db.Integer, nullable=False, default=0)

    items = db.relationship(
        'MealEquivalentItem',
        back_populates='option',
        cascade='all, delete-orphan',
        lazy='joined',
        order_by='MealEquivalentItem.position',
    )

    def totals(self):
        totals = {'kcals': 0.0, 'proteins': 0.0, 'lipids': 0.0, 'carbs': 0.0}
        for item in self.items or []:
            row = item.to_dict()
            totals['kcals'] += row['kcals']
            totals['proteins'] += row['proteins']
            totals['lipids'] += row['lipids']
            totals['carbs'] += row['carbs']
        return totals

    def to_dict(self):
        totals = self.totals()
        return {
            'id': self.id,
            'meal_number': self.meal_number,
            'label': self.label or '',
            'position': self.position,
            'items': [item.to_dict() for item in (self.items or [])],
            'kcals': totals['kcals'],
            'proteins': totals['proteins'],
            'lipids': totals['lipids'],
            'carbs': totals['carbs'],
        }


class MealEquivalentItem(db.Model):
    """Aliment d'un repas équivalent."""
    __tablename__ = 'meal_equivalent_item'
    id = db.Column(db.Integer, primary_key=True)
    option_id = db.Column(
        db.Integer, db.ForeignKey('meal_equivalent_option.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    food_id = db.Column(db.Integer, db.ForeignKey('food.id'), nullable=False)
    quantity = db.Column(db.Float, nullable=False, default=100)
    position = db.Column(db.Integer, nullable=False, default=0)

    food = db.relationship('Food')
    option = db.relationship('MealEquivalentOption', back_populates='items')

    def to_dict(self):
        factor = (self.quantity or 100) / 100.0
        return {
            'food_id': self.food_id,
            'food_name': self.food.name if self.food else '',
            'quantity': self.quantity,
            'kcals': (self.food.kcal or 0) * factor if self.food else 0,
            'proteins': (self.food.proteins or 0) * factor if self.food else 0,
            'lipids': (self.food.lipids or 0) * factor if self.food else 0,
            'carbs': (self.food.carbs or 0) * factor if self.food else 0,
        }


class WeeklyBilanMarking(db.Model):
    """Track which athletes have had their weekly bilan reviewed by a coach"""
    id = db.Column(db.Integer, primary_key=True)
    coach_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False, index=True)
    athlete_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False, index=True)
    week_start = db.Column(db.Date, nullable=False, index=True)  # Monday of the week
    marked_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)  # marked_at + 7 days
    
    # Relationships
    coach = db.relationship('User', foreign_keys=[coach_id], backref='markings_made')
    athlete = db.relationship('User', foreign_keys=[athlete_id], backref='markings_received')
    
    __table_args__ = (
        db.UniqueConstraint('coach_id', 'athlete_id', 'week_start', name='uq_coach_athlete_week'),
    )
    
    def is_expired(self):
        return datetime.utcnow() > self.expires_at
    
    def __repr__(self):
        return f'<WeeklyBilanMarking coach={self.coach_id} athlete={self.athlete_id} week={self.week_start}>'

class Objective(db.Model):
    """Objectives for athletes"""
    id = db.Column(db.Integer, primary_key=True)
    athlete_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False, index=True)
    title = db.Column(db.String(256), nullable=False)
    description = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, onupdate=datetime.utcnow, nullable=False, default=datetime.utcnow)
    
    # Relationship
    athlete = db.relationship('User', foreign_keys=[athlete_id], backref='objectives')
    
    def __repr__(self):
        return f'<Objective {self.title} for athlete={self.athlete_id}>'

    def to_dict(self):
        return {
            'id': self.id,
            'athlete_id': self.athlete_id,
            'title': self.title,
            'description': self.description,
        }


class MobileWeeklyBilanMarking(db.Model):
    """Markings Easy Bilan Hebdo for the mobile app (separate table from web WeeklyBilanMarking)."""
    __tablename__ = 'mobile_weekly_bilan_marking'
    id = db.Column(db.Integer, primary_key=True)
    athlete_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    week_start = db.Column(db.Date, nullable=False, index=True)
    done = db.Column(db.Boolean, nullable=False, default=True)
    athlete_note = db.Column(db.Text, nullable=True)
    athlete_note_json = db.Column(db.Text, nullable=True)
    athlete_note_updated_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint('athlete_id', 'week_start', name='uq_mobile_bilan_athlete_week'),
        )

    def note_dict(self):
        import json
        payload = None
        if self.athlete_note_json:
            try:
                payload = json.loads(self.athlete_note_json)
            except Exception:
                payload = None
        if not isinstance(payload, dict):
            payload = {}
        if not self.athlete_note and not payload:
            return None
        data = {
            'summary': self.athlete_note,
            'answers': payload,
            'updated_at': self.athlete_note_updated_at.isoformat() if self.athlete_note_updated_at else None,
        }
        for key in (
            'hunger', 'fatigue', 'energy_crash', 'energy_crash_time',
            'exercise_difficulty', 'other',
        ):
            data[key] = payload.get(key)
        return data

    def to_dict(self):
        return {
            'id': self.id,
            'athlete_id': self.athlete_id,
            'week_start': self.week_start.isoformat(),
            'done': bool(self.done),
            'athlete_note': self.note_dict(),
        }



class SecurityEvent(db.Model):
    """Tentatives suspectes / abus — visible uniquement par role admin."""
    __tablename__ = 'security_event'

    id = db.Column(db.Integer, primary_key=True)
    event_type = db.Column(db.String(64), nullable=False, index=True)
    severity = db.Column(db.String(16), nullable=False, default='info', index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True, index=True)
    ip = db.Column(db.String(64), nullable=True, index=True)
    path = db.Column(db.String(255), nullable=True)
    detail_json = db.Column(db.Text, nullable=True)
    reviewed = db.Column(db.Boolean, nullable=False, default=False)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    reviewed_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)

    user = db.relationship('User', foreign_keys=[user_id])
    reviewed_by = db.relationship('User', foreign_keys=[reviewed_by_id])

    def to_dict(self):
        import json
        detail = {}
        if self.detail_json:
            try:
                detail = json.loads(self.detail_json)
            except (TypeError, ValueError):
                detail = {'raw': self.detail_json}
        u = self.user
        return {
            'id': self.id,
            'event_type': self.event_type,
            'severity': self.severity,
            'user_id': self.user_id,
            'user_name': (u.display_name or u.username) if u else None,
            'user_role': u.role if u else None,
            'ip': self.ip,
            'path': self.path,
            'detail': detail,
            'reviewed': bool(self.reviewed),
            'reviewed_at': self.reviewed_at.isoformat() if self.reviewed_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

class SubscriptionPayment(db.Model):
    """Paiement / changement d'abonnement (Stripe ou upgrade manuel admin)."""
    __tablename__ = 'subscription_payment'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    # athlete_independent | athlete_free | coach_tier
    kind = db.Column(db.String(32), nullable=False)
    target_tier = db.Column(db.Integer, nullable=True)  # coach 0-3 ; null pour athlete
    amount_euros = db.Column(db.Float, nullable=False, default=0)
    billing_period = db.Column(db.String(16), nullable=False, default='monthly')
    # stripe | admin_manual
    source = db.Column(db.String(24), nullable=False, default='stripe')
    # pending | paid | refused | cancelled
    status = db.Column(db.String(16), nullable=False, default='pending', index=True)
    stripe_session_id = db.Column(db.String(255), nullable=True, unique=True, index=True)
    stripe_payment_intent = db.Column(db.String(255), nullable=True)
    apple_product_id = db.Column(db.String(128), nullable=True, index=True)
    apple_transaction_id = db.Column(db.String(128), nullable=True, unique=True, index=True)
    apple_original_transaction_id = db.Column(db.String(128), nullable=True, index=True)
    note = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    resolved_at = db.Column(db.DateTime, nullable=True)
    resolved_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)

    user = db.relationship('User', foreign_keys=[user_id], backref='subscription_payments')
    resolved_by = db.relationship('User', foreign_keys=[resolved_by_id])

    def to_dict(self):
        u = self.user
        rb = self.resolved_by
        return {
            'id': self.id,
            'user_id': self.user_id,
            'user_name': (u.display_name or u.username) if u else None,
            'user_email': (u.email or u.username) if u else None,
            'user_role': u.role if u else None,
            'kind': self.kind,
            'target_tier': self.target_tier,
            'amount_euros': float(self.amount_euros or 0),
            'billing_period': self.billing_period,
            'source': self.source,
            'status': self.status,
            'stripe_session_id': self.stripe_session_id,
            'apple_product_id': self.apple_product_id,
            'apple_transaction_id': self.apple_transaction_id,
            'note': self.note,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'resolved_at': self.resolved_at.isoformat() if self.resolved_at else None,
            'resolved_by_id': self.resolved_by_id,
            'resolved_by_name': (rb.display_name or rb.username) if rb else None,
        }



class AthleteExercisePersonalNote(db.Model):
    """Note perso athlète sur un exercice (réglages) — rappelée à chaque séance de cet exo."""
    __tablename__ = 'athlete_exercise_personal_note'
    id = db.Column(db.Integer, primary_key=True)
    athlete_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    exercise = db.Column(db.String(192), nullable=False)
    body = db.Column(db.Text, nullable=False, default='')
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint('athlete_id', 'exercise', name='uq_athlete_exercise_personal_note'),
    )

    def to_dict(self):
        return {
            'athlete_id': self.athlete_id,
            'exercise': self.exercise,
            'body': self.body or '',
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }


class CoachAthletePrivateNote(db.Model):
    """Note libre privée du coach sur un athlète (invisible côté athlète)."""
    __tablename__ = 'coach_athlete_private_note'
    id = db.Column(db.Integer, primary_key=True)
    coach_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    athlete_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    body = db.Column(db.Text, nullable=False, default='')
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint('coach_id', 'athlete_id', name='uq_coach_athlete_private_note'),
    )

    def to_dict(self):
        return {
            'athlete_id': self.athlete_id,
            'note': self.body or '',
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
