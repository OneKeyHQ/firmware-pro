#include <stddef.h>

#include "se_thd89.h"

#define SE_VERSION_TRIPLET_MASK 0x00FFFFFFU

static const uint8_t se_addresses[] = {
    THD89_1ST_ADDRESS,
    THD89_2ND_ADDRESS,
    THD89_3RD_ADDRESS,
    THD89_4TH_ADDRESS,
};

static secbool se_parse_version_component(const char **cursor,
                                          uint8_t *component) {
  uint16_t value = 0;
  bool has_digit = false;

  while (**cursor >= '0' && **cursor <= '9') {
    value = value * 10U + (uint8_t)(**cursor - '0');
    if (value > UINT8_MAX) {
      return secfalse;
    }
    has_digit = true;
    (*cursor)++;
  }
  if (!has_digit) {
    return secfalse;
  }
  *component = (uint8_t)value;
  return sectrue;
}

static secbool se_read_version_number(uint8_t address, uint32_t *number) {
  char version[16] = {0};
  int version_len = se_get_version(address, version, sizeof(version) - 1U);
  if (version_len <= 0 || version_len >= (int)sizeof(version)) {
    return secfalse;
  }
  version[version_len] = '\0';

  const char *cursor = version;
  *number = 0;
  for (uint8_t index = 0; index < 4; index++) {
    uint8_t component;
    if (se_parse_version_component(&cursor, &component) != sectrue) {
      return secfalse;
    }
    *number |= (uint32_t)component << (index * 8);
    if (*cursor == '\0') {
      return index >= 2 ? sectrue : secfalse;
    }
    if (*cursor != '.' || index == 3) {
      return secfalse;
    }
    cursor++;
  }
  return secfalse;
}

static secbool se_version_at_least(uint32_t version, uint32_t required) {
  for (unsigned int i = 0; i < 4; i++) {
    uint8_t component = version >> (i * 8U);
    uint8_t minimum = required >> (i * 8U);
    if (component != minimum) {
      return component > minimum ? sectrue : secfalse;
    }
  }
  return sectrue;
}

static secbool se_versions_at_least(uint32_t minimum,
                                    const uint32_t *image_versions,
                                    const uint8_t *image_locations,
                                    bool reject_se1_downgrade) {
  for (size_t i = 0; i < sizeof(se_addresses); i++) {
    uint32_t version;
    uint32_t required = minimum;
    if (image_locations && image_locations[i]) {
      version = image_versions[i];
      if (i == 0 && reject_se1_downgrade) {
        uint32_t current;
        // Preserve the SE1 downgrade check against the image's version triplet.
        if (se_read_version_number(se_addresses[i], &current) != sectrue ||
            se_version_at_least(version & SE_VERSION_TRIPLET_MASK, current) !=
                sectrue) {
          return secfalse;
        }
      }
    } else {
      if (se_read_version_number(se_addresses[i], &version) != sectrue) {
        return secfalse;
      }
      // The running-version check uses major, minor and patch, as at startup.
      version &= SE_VERSION_TRIPLET_MASK;
      required &= SE_VERSION_TRIPLET_MASK;
    }

    if (se_version_at_least(version, required) != sectrue) {
      return secfalse;
    }
  }
  return sectrue;
}

secbool se_all_versions_at_least(uint8_t required_major, uint8_t required_minor,
                                 uint8_t required_patch) {
  uint32_t minimum = required_major | ((uint32_t)required_minor << 8) |
                     ((uint32_t)required_patch << 16);
  return se_versions_at_least(minimum, NULL, NULL, false);
}

secbool se_upgrade_versions_at_least(uint32_t minimum,
                                     const uint32_t image_versions[4],
                                     const uint8_t image_locations[4],
                                     bool reject_se1_downgrade) {
  if (minimum == 0) {
    return sectrue;
  }
  return se_versions_at_least(minimum, image_versions, image_locations,
                              reject_se1_downgrade);
}
