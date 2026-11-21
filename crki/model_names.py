ELEMENTS = ("Hydron", "Helion", "Lithra", "Beryx", "Boran", "Karbon", "Nitra", "Oxion", "Fluora", "Neora",
            "Natrix", "Magnis", "Alumen", "Silix", "Phosra", "Sulfra", "Chlora", "Argos", "Kalix", "Calcis")


def model_name(index, small=False):
    base = ELEMENTS[index % len(ELEMENTS)]
    return f"{base} {index + 1}{' Lite' if small else ''}"
