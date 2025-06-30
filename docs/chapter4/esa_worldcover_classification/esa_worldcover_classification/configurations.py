AWS_STAC_API = "https://earth-search.aws.element84.com/v1"
PLANETARY_COMPUTER_STAC_API = "https://planetarycomputer.microsoft.com/api/stac/v1"
PLANETARY_COMPUTER_TOKEN_URL = (
    "https://planetarycomputer.microsoft.com/api/sas/v1/token"
)

# CLASS_MAPPING = {
#     10: 1,  # Vegetation
#     20: 1,
#     30: 1,
#     40: 1,
#     90: 1,
#     95: 1,
#     80: 2,  # Water
#     50: 3,  # Building
#     60: 4,  # Soil
#     100: 4,
#     70: 5,  # Snow and Ice
# }

CLASS_MAPPING = {
    10: 1,  # Vegetation
    20: 1,
    30: 1,
    40: 1,
    90: 1,
    95: 1,
    80: 2,  # Water
    50: 3,  # Building
    60: 1,  # Soil
    100: 1,
    70: 4,  # Snow and Ice
}
