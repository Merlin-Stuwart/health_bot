def calculate_targets(height, weight, age, gender):
    if gender == "male":
        bmr = 10 * weight + 6.25 * height - 5 * age + 5
    else:
        bmr = 10 * weight + 6.25 * height - 5 * age - 161

    maintenance = int(bmr * 1.4)
    target = maintenance - 500
    protein = int(weight * 1.6)

    return target, protein
