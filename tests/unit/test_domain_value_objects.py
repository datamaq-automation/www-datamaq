"""tests/unit/test_domain_value_objects.py"""

import pytest

from src.domain.common.value_objects import Price, Slug


def test_slug_value_object_valid():
    """Valida que slugs correctos no lancen excepciones y se comporten como strings."""
    s1 = Slug.validate("mi-slug-valido-123")
    assert s1 == "mi-slug-valido-123"
    assert isinstance(s1, Slug)
    assert isinstance(s1, str)


def test_slug_value_object_invalid():
    """Valida que slugs incorrectos (con mayúsculas, espacios o caracteres especiales) lancen ValueError."""
    with pytest.raises(ValueError, match="Slug inválido"):
        Slug.validate("Slug-Con-Mayusculas")

    with pytest.raises(ValueError, match="Slug inválido"):
        Slug.validate("slug con espacios")

    with pytest.raises(ValueError, match="Slug inválido"):
        Slug.validate("slug_con_guion_bajo")

    with pytest.raises(ValueError, match="Slug inválido"):
        Slug.validate("slug-con-simbolos$")


def test_price_value_object_valid():
    """Valida que precios válidos (positivos o cero) no lancen excepciones y se comporten como floats."""
    p1 = Price.validate(199.99)
    p2 = Price.validate(0.0)
    assert p1 == 199.99
    assert p2 == 0.0
    assert isinstance(p1, Price)
    assert isinstance(p1, float)


def test_price_value_object_invalid():
    """Valida que precios negativos lancen ValueError."""
    with pytest.raises(ValueError, match="Precio inválido"):
        Price.validate(-10.50)

    with pytest.raises(ValueError, match="Precio inválido"):
        Price.validate(-0.01)


def test_domain_exceptions():
    """Valida la jerarquía de excepciones de dominio."""
    from src.domain.common.exceptions import DomainError, EntityNotFoundError

    err = EntityNotFoundError("No encontrado")
    assert isinstance(err, DomainError)
    assert isinstance(err, Exception)


def test_content_and_lms_entities():
    """Valida la instanciación de entidades de dominio de contenido y LMS."""
    from src.domain.content.entities import ServiceCard, TelemetryPlan
    from src.domain.lms.entities import Course, Instructor

    card = ServiceCard(
        id="srv-1",
        title="Retrofit IoT",
        description="Desc",
        problem="Prob",
        key_points=["k1"],
    )
    assert card.id == "srv-1"

    plan = TelemetryPlan(id="p1", name="Básico", price="$0", tagline="Monitoreo base")
    assert plan.name == "Básico"

    instructor = Instructor(
        id="inst-1",
        name="Agustín",
        role="Docente",
        photo="/img/agustin.webp",
        bio="Bio",
    )
    course = Course(
        id="c1",
        slug=Slug.validate("curso-iot"),
        title="Curso IoT",
        description_short="Corto",
        description_long="Largo",
        duration="10h",
        level="Inicial",
        instructor=instructor,
    )
    assert course.slug == "curso-iot"
