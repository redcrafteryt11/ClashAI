ELEMENTS = ("Hydron", "Helion", "Lithra", "Beryx", "Boran", "Karbon", "Nitra", "Oxion", "Fluora", "Neora",
            "Natrix", "Magnis", "Alumen", "Silix", "Phosra", "Sulfra", "Chlora", "Argos", "Kalix", "Calcis",
            "Skandra", "Titanos", "Vanyx", "Chromis", "Mangora", "Ferrox", "Kobaltis", "Nickra", "Cuprion", "Zinora",
            "Gallix", "Germos", "Arsis", "Selena", "Bromix", "Kryon", "Rubyx", "Strontis", "Yttra", "Zirkon",
            "Niobra", "Molyx", "Techna", "Ruthen", "Rhodos", "Pallas", "Argentum", "Cadmis", "Indira", "Stannos")


def model_name(index, small=False):
    base = ELEMENTS[index % len(ELEMENTS)]
    return f"{base} {index + 1}{' Lite' if small else ''}"
