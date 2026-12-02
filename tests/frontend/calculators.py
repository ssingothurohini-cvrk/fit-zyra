def calculate_bmi(weight_kg: float, height_cm: float) -> float:
    if weight_kg <= 0 or height_cm <= 0:
        raise ValueError("Weight and height must be greater than zero.")
    return weight_kg / (height_cm / 100) ** 2


def estimate_daily_calories(
    weight_kg: float,
    height_cm: float,
    age_years: int,
    formula_sex: str,
    activity_factor: float,
) -> tuple[int, int]:
    if weight_kg <= 0 or height_cm <= 0:
        raise ValueError("Weight and height must be greater than zero.")
    if not 18 <= age_years <= 120:
        raise ValueError("This estimate is intended for adults aged 18 to 120.")
    if formula_sex not in {"female", "male"}:
        raise ValueError("Choose a supported equation constant.")
    if activity_factor <= 0:
        raise ValueError("Activity factor must be greater than zero.")

    sex_constant = -161 if formula_sex == "female" else 5
    resting_calories = (
        10 * weight_kg + 6.25 * height_cm - 5 * age_years + sex_constant
    )
    return round(resting_calories), round(resting_calories * activity_factor)
