from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import User


class UserRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_email(self, email: str) -> User | None:
        return self.db.query(User).filter(User.email == email).first()

    def get_by_id(self, user_id: int) -> User | None:
        return self.db.get(User, user_id)

    def list_users(
        self,
        search: str | None = None,
        is_staff: bool | None = None,
        is_active: bool | None = None,
        page: int = 1,
        limit: int = 20,
    ) -> tuple[list[User], int]:
        stmt = self.db.query(User)
        if search:
            like = f"%{search.strip()}%"
            stmt = stmt.filter(
                or_(
                    User.email.ilike(like),
                    User.first_name.ilike(like),
                    User.last_name.ilike(like),
                )
            )
        if is_staff is not None:
            stmt = stmt.filter(User.is_staff == is_staff)
        if is_active is not None:
            stmt = stmt.filter(User.is_active == is_active)
        total = stmt.count()
        items = (
            stmt.order_by(User.created_at.desc(), User.id.desc())
            .offset((page - 1) * limit)
            .limit(limit)
            .all()
        )
        return items, total

    def create(self, email: str, password_hash: str, first_name: str, last_name: str,
               role, declaration_titular: bool, is_staff: bool, phone: str | None, whatsapp: str | None,
               has_title_or_authorization: bool = False) -> User:
        user = User(
            email=email,
            password_hash=password_hash,
            first_name=first_name,
            last_name=last_name,
            role=role,
            declaration_titular=declaration_titular,
            has_title_or_authorization=has_title_or_authorization,
            is_staff=is_staff,
            phone=phone,
            whatsapp=whatsapp,
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def delete(self, user: User) -> None:
        self.db.delete(user)
        self.db.commit()