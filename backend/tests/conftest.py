import pytest
from sqlalchemy.orm import Session, sessionmaker

from app.core.database import Base
from app.core.database import build_engine


@pytest.fixture(autouse=True)
def payments_disabled():
    """Los tests publican sin pagar ni esperar aprobación; los específicos reactivan el gate."""
    from app.core.config import get_settings

    from app.api.ratelimit import clear_rate_limits

    settings = get_settings()
    original_payments = settings.payments_required
    original_review = settings.publication_review_required
    original_auto_migrate = settings.db_auto_migrate
    original_rate_limit = settings.rate_limit_enabled
    settings.payments_required = False
    settings.publication_review_required = False
    settings.db_auto_migrate = False
    settings.rate_limit_enabled = False
    clear_rate_limits()
    yield
    settings.payments_required = original_payments
    settings.publication_review_required = original_review
    settings.db_auto_migrate = original_auto_migrate
    settings.rate_limit_enabled = original_rate_limit
    clear_rate_limits()


@pytest.fixture()
def db_session():
    engine = build_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    TestSession: sessionmaker = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session: Session = TestSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()