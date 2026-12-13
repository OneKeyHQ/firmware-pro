#include "emmc_fs.h"
#include "debug_utils.h"

EMMC_WRAPPER_STATUS emmc_wrapper_status = {0};

PARTITION VolToPart[FF_VOLUMES] = {
    {0, 1}, // Onekey Data
    {0, 2}, // User Data
};

// misc
void emmc_fs_dbgex_set(const char* msg)
{
    strncpy(emmc_wrapper_status.debug_extra, msg, 64);
}
void emmc_fs_dbgex_append(const char* msg)
{
    strncat(emmc_wrapper_status.debug_extra, msg, 64 - strlen(emmc_wrapper_status.debug_extra));
}
void emmc_fs_dbgex_clr()
{
    memset(emmc_wrapper_status.debug_extra, '\0', 64);
}
void emmc_fs_format_status(char* str, size_t str_len)
{
    if ( str_len == 0 )
        return;
    str[0] = '\0';

    // clang-format off
    mini_snprintf(
        str, str_len, 
        "\nis_inited=%s\nis_mounted_onekey_data=%s\nis_mounted_user_data=%s\nfrom_function=%s\nff_call=%s\nff_result=%x\ndebug_extra=%s\n",
        emmc_wrapper_status.is_inited?"True":"False",
        emmc_wrapper_status.is_mounted_onekey_data?"True":"False",
        emmc_wrapper_status.is_mounted_user_data?"True":"False",
        emmc_wrapper_status.from_function,
        emmc_wrapper_status.ff_call,
        emmc_wrapper_status.ff_result,
        emmc_wrapper_status.debug_extra
    );
    // clang-format on
}

// basic

bool emmc_fs_init()
{
    // status update
    OKEMMC_DBG_STATUS_SETUP();

    if ( emmc_wrapper_status.is_inited )
        return false;

    emmc_init();

    emmc_wrapper_status.is_inited = true;

    return true;
}

bool emmc_fs_uninit()
{
    // status update
    OKEMMC_DBG_STATUS_SETUP();

    if ( !emmc_wrapper_status.is_inited )
        return false;

    emmc_deinit();

    emmc_wrapper_status.is_inited = false;

    return true;
}

bool emmc_fs_recreate(bool partition_table, bool onekey_data, bool user_data)
{
    // status update
    OKEMMC_DBG_STATUS_SETUP();

    // reset status
    emmc_wrapper_status.is_mounted_onekey_data = false;
    emmc_wrapper_status.is_mounted_user_data = false;

    // partition table
    BYTE work[FF_MAX_SS];
    LBA_t plist[] = {BOOT_EMMC_BLOCKS, 100}; // 1G sectors for 1st partition and left all for 2nd partition
    if ( partition_table )
    {
        ExecuteCheck_OKEMMC_SIMPLE(f_fdisk(0, plist, work));
    }

    // filesystem
    MKFS_PARM mk_para = {
        .fmt = FM_FAT32,
    };
    if ( partition_table || onekey_data )
    {
        ExecuteCheck_OKEMMC_SIMPLE(f_mkfs("0:", &mk_para, work, sizeof(work)));
        ExecuteCheck_OKEMMC_SIMPLE(f_mount(&emmc_wrapper_status.fs_obj_onekeyData, "0:", 1));

        // set label
        ExecuteCheck_OKEMMC_SIMPLE(f_setlabel("0:Onekey Data"));

        // create folders and files to avoid stuck in boardloader
        // this should be kept if we switch to use command to upload files
        // FIL res_flag;
        // ExecuteCheck_OKEMMC_SIMPLE(f_mkdir("0:res"));
        // ExecuteCheck_OKEMMC_SIMPLE(f_open(&res_flag, "0:res/.ONEKEY_RESOURCE", FA_CREATE_NEW | FA_WRITE));
        // ExecuteCheck_OKEMMC_SIMPLE(f_close(&res_flag));
        // ExecuteCheck_OKEMMC_SIMPLE(f_mkdir("0:boot"));

        ExecuteCheck_OKEMMC_SIMPLE(f_unmount("0:"));
    }
    if ( partition_table || user_data )
    {
        ExecuteCheck_OKEMMC_SIMPLE(f_mkfs("1:", &mk_para, work, sizeof(work)));
        ExecuteCheck_OKEMMC_SIMPLE(f_mount(&emmc_wrapper_status.fs_obj_userData, "1:", 1));

        ExecuteCheck_OKEMMC_SIMPLE(f_setlabel("1:User Data"));

        ExecuteCheck_OKEMMC_SIMPLE(f_unmount("1:"));
    }

    return true;
}

bool emmc_fs_is_partitioned()
{
    // status update
    OKEMMC_DBG_STATUS_SETUP();

    // since there is no other ways, we check it by mount the partition
    FATFS fs_obj_test;
    ExecuteCheck_OKEMMC_SIMPLE(f_mount(&fs_obj_test, "0:", 1));
    ExecuteCheck_OKEMMC_SIMPLE(f_unmount("0:"));
    // ExecuteCheck_OKEMMC_SIMPLE(f_mount(&fs_obj_test, "1:", 1));
    // ExecuteCheck_OKEMMC_SIMPLE(f_unmount("1:"));
    return true;
}

bool emmc_fs_mount(bool onekey_data, bool user_data)
{
    // status update
    OKEMMC_DBG_STATUS_SETUP();

    if ( !emmc_wrapper_status.is_inited )
        return false;

    if ( onekey_data )
    {
        ExecuteCheck_OKEMMC_SIMPLE(f_mount(&emmc_wrapper_status.fs_obj_onekeyData, "0:", 1));
        emmc_wrapper_status.is_mounted_onekey_data = true;
    }
    if ( user_data )
    {
        ExecuteCheck_OKEMMC_SIMPLE(f_mount(&emmc_wrapper_status.fs_obj_userData, "1:", 1));
        emmc_wrapper_status.is_mounted_user_data = true;
    }
    return true;
}

bool emmc_fs_unmount(bool onekey_data, bool user_data)
{
    // status update
    OKEMMC_DBG_STATUS_SETUP();

    if ( !emmc_wrapper_status.is_inited )
        return false;

    if ( onekey_data )
    {
        ExecuteCheck_OKEMMC_SIMPLE(f_unmount("0:"));
        emmc_wrapper_status.is_mounted_onekey_data = false;
    }
    if ( user_data )
    {
        ExecuteCheck_OKEMMC_SIMPLE(f_unmount("1:"));
        emmc_wrapper_status.is_mounted_user_data = false;
    }
    return true;
}

FRESULT emmc_fs_f_stat(const TCHAR* path_buff, FILINFO* fno)
{
    // this is the wrapper function that could handle root volume
    // f_stat will give error if you pass "0:" to it

    FRESULT fresult;

    if ( path_buff == NULL || path_buff[0] == '\0' )
    {
        fresult = FR_INVALID_NAME;
    }
    // check if it's volume root
    else if ( strcmp(path_buff, "0:") == 0 || strcmp(path_buff, "1:") == 0 )
    {
        // wipe and fill FILINFO as f_stat won't work on root folder
        if ( fno != NULL )
        {
            memset(fno, 0x00, sizeof(FILINFO));
            // copy over path
            memcpy(fno->fname, path_buff, 2);
            // root must be a directory
            fno->fattrib |= AM_DIR;
        }
        // root must exist, return true
        fresult = FR_OK;
    }
    else
    {
        // non root case, do the actual check
        fresult = f_stat(path_buff, fno);
    }

    strncpy(emmc_wrapper_status.ff_call, "emmc_fs_f_stat(const TCHAR* path_buff, FILINFO* fno)", 128);
    emmc_wrapper_status.ff_result = fresult;
    return fresult;
}

bool emmc_fs_path_type(const char* path, PathType* path_type)
{
    FILINFO file_info;
    FRESULT res = f_stat(path, &file_info);
    if ( res != FR_OK )
    {
        return false;
    }
    if ( path_type == NULL )
    {
        return true;
    }
    if ( file_info.fattrib & AM_DIR )
    {
        *path_type = PATH_DIR;
    }
    else
    {
        *path_type = PATH_FILE;
    }
    return true;
}

bool emmc_fs_path_exist(const char* path_buff)
{
    // status update
    OKEMMC_DBG_STATUS_SETUP();

    return (emmc_fs_f_stat(path_buff, NULL) == FR_OK);
}

// please note, this function returns true even the path not exist
// use file_info->path_exist instead
bool emmc_fs_path_info(const char* path_buff, EMMC_PATH_INFO* file_info)
{
    // status update
    OKEMMC_DBG_STATUS_SETUP();

    if ( !emmc_wrapper_status.is_inited || file_info == NULL )
        return false;

    memset(file_info, 0x00, sizeof(*file_info));

    // get info
    FILINFO finfo;
    switch ( emmc_fs_f_stat(path_buff, &finfo) )
    {
    case FR_NO_FILE:
    case FR_NO_PATH:
        file_info->path_exist = false;
        return true;
        break;
    case FR_OK:
        file_info->path_exist = true;
        file_info->size = finfo.fsize;
        file_info->date.year = (finfo.fdate >> 9) + 1980;
        file_info->date.month = (finfo.fdate >> 5) & 15;
        file_info->date.day = finfo.fdate & 31;
        file_info->time.hour = (finfo.ftime >> 11);
        file_info->time.minute = (finfo.ftime >> 5) & 63;
        file_info->time.second = finfo.ftime & 31;
        file_info->attrib.readonly = (finfo.fattrib & AM_RDO);
        file_info->attrib.hidden = (finfo.fattrib & AM_HID);
        file_info->attrib.system = (finfo.fattrib & AM_SYS);
        file_info->attrib.archive = (finfo.fattrib & AM_ARC);
        file_info->attrib.directory = (finfo.fattrib & AM_DIR);
        return true;
        break;
    default:
        return false;
        break;
    }

    // should not reach here
    return false;
}

// directory paths include a trailing NUL in addition to the FatFs maximum name.
#define EMMC_FS_PATH_CAPACITY (FF_MAX_LFN + 1)
#define EMMC_FS_MAX_DIR_DEPTH 16

static size_t emmc_fs_path_len(const char* path)
{
    size_t len = 0;
    while ( len < EMMC_FS_PATH_CAPACITY && path[len] != '\0' )
        len++;
    return len;
}

static bool emmc_fs_path_copy(char* destination, const char* source)
{
    size_t source_len = emmc_fs_path_len(source);
    if ( source_len == 0 || source_len == EMMC_FS_PATH_CAPACITY )
        return false;

    memcpy(destination, source, source_len + 1);
    return true;
}

static bool emmc_fs_path_append(char* path, size_t path_len, bool add_separator, const char* child)
{
    size_t child_len = emmc_fs_path_len(child);
    size_t separator_len = add_separator ? 1 : 0;
    if ( child_len == EMMC_FS_PATH_CAPACITY || path_len + separator_len + child_len >= EMMC_FS_PATH_CAPACITY )
        return false;

    if ( add_separator )
        path[path_len++] = '/';
    memcpy(&path[path_len], child, child_len + 1);
    return true;
}

static bool emmc_fs_dir_result_ok(FRESULT result, const char* call)
{
    strncpy(emmc_wrapper_status.ff_call, call, sizeof(emmc_wrapper_status.ff_call));
    emmc_wrapper_status.ff_result = result;
    return result == FR_OK;
}

static bool emmc_fs_dir_close_on_failure(DIR* dir)
{
    f_closedir(dir);
    return false;
}

// permission

static bool emmc_fs_fix_permission_internal(char* path_buff_internal, uint32_t depth, bool apply)
{
    // status update
    OKEMMC_DBG_STATUS_SETUP();

    FILINFO finfo;
    DIR dir;

    // make sure path exists
    if ( !emmc_fs_path_exist(path_buff_internal) )
        return false;

    // open and walk through
    if ( !emmc_fs_dir_result_ok(f_opendir(&dir, path_buff_internal), "f_opendir") )
        return false;
    size_t i = strlen(path_buff_internal);
    for ( ;; )
    {
        // read next file
        if ( !emmc_fs_dir_result_ok(f_readdir(&dir, &finfo), "f_readdir") )
            return emmc_fs_dir_close_on_failure(&dir);

        // if empty, no more files
        if ( finfo.fname[0] == 0 )
            break;

        // if current dir, skip
        if ( strcmp(finfo.fname, ".") == 0 || strcmp(finfo.fname, "..") == 0 )
            continue;

        // get full path
        if ( !emmc_fs_path_append(path_buff_internal, i, i != 2, finfo.fname) )
        {
            emmc_fs_dbgex_set("path length overflow");
            return emmc_fs_dir_close_on_failure(&dir);
        }

        // remove all attribute
        if ( apply && !emmc_fs_dir_result_ok(
                          f_chmod(path_buff_internal, 0, AM_RDO | AM_HID | AM_SYS | AM_ARC), "f_chmod"
                      ) )
        {
            path_buff_internal[i] = '\0';
            return emmc_fs_dir_close_on_failure(&dir);
        }

        // if is dir
        if ( finfo.fattrib & AM_DIR )
        {
            // self invoke
            // Root is depth zero, and only 16 child directories may be entered.
            if ( depth >= EMMC_FS_MAX_DIR_DEPTH )
            {
                path_buff_internal[i] = '\0';
                emmc_fs_dbgex_set("directory depth overflow");
                return emmc_fs_dir_close_on_failure(&dir);
            }
            if ( !emmc_fs_fix_permission_internal(path_buff_internal, depth + 1, apply) )
            {
                path_buff_internal[i] = '\0';
                return emmc_fs_dir_close_on_failure(&dir);
            }
        }

        // reset path
        path_buff_internal[i] = '\0';
    }
    if ( !emmc_fs_dir_result_ok(f_closedir(&dir), "f_closedir") )
        return false;

    // no error, all done
    return true;
}

bool emmc_fs_fix_permission(bool onekey_data, bool user_data)
{
    // status update
    OKEMMC_DBG_STATUS_SETUP();

    if ( !emmc_wrapper_status.is_inited )
        return false;

    if ( (onekey_data && !emmc_wrapper_status.is_mounted_onekey_data) ||
         (user_data && !emmc_wrapper_status.is_mounted_user_data) )
        return false;

    // Check both trees before changing attributes on either volume.
    char path[EMMC_FS_PATH_CAPACITY];
    for ( int pass = 0; pass < 2; pass++ )
    {
        if ( onekey_data )
        {
            strcpy(path, "0:");
            if ( !emmc_fs_fix_permission_internal(path, 0, pass != 0) )
                return false;
        }
        if ( user_data )
        {
            strcpy(path, "1:");
            if ( !emmc_fs_fix_permission_internal(path, 0, pass != 0) )
                return false;
        }
    }
    return true;
}

// file

bool emmc_fs_file_read(
    const char* path_buff, uint32_t offset, void* buff, uint32_t target_len, uint32_t* processed_len
)
{
    // status update
    OKEMMC_DBG_STATUS_SETUP();

    if ( !emmc_wrapper_status.is_inited )
        return false;

    FIL fhandle;

    // make sure path exists
    if ( !emmc_fs_path_exist(path_buff) )
        return false;

    // open
    ExecuteCheck_OKEMMC_SIMPLE(f_open(&fhandle, path_buff, FA_READ));
    // seek
    ExecuteCheck_OKEMMC_SIMPLE(f_lseek(&fhandle, offset));
    // read
    ExecuteCheck_OKEMMC_SIMPLE(f_read(&fhandle, buff, target_len, (UINT*)processed_len));
    // close
    ExecuteCheck_OKEMMC_SIMPLE(f_close(&fhandle));

    return true;
}

bool emmc_fs_file_write(
    const char* path_buff, uint32_t offset, void* buff, uint32_t target_len, uint32_t* processed_len,
    bool overwrite, bool append
)
{
    // status update
    OKEMMC_DBG_STATUS_SETUP();

    if ( !emmc_wrapper_status.is_inited )
        return false;

    FIL fhandle;
    BYTE fopenmodes;

    // handle overwrite
    switch ( emmc_fs_f_stat(path_buff, NULL) )
    {
    case FR_OK: // exists
        if ( overwrite && append )
        {
            // can't enable both
            emmc_fs_dbgex_set("file exists, overwrite and append both enabled!");
            return false;
        }
        else if ( overwrite )
        {
            // overwrite enabled
            ExecuteCheck_OKEMMC_SIMPLE(f_unlink(path_buff)); // remove it
            fopenmodes = FA_CREATE_NEW | FA_WRITE;
            break;
        }
        else if ( append )
        {
            // append disabled
            fopenmodes = FA_OPEN_EXISTING | FA_WRITE;
            break;
        }
        else
        {
            // file exists but non enabled
            emmc_fs_dbgex_set("file exists, overwrite and append both disabled!");
            return false;
        }
    case FR_NO_FILE: // do nothing
        fopenmodes = FA_CREATE_NEW | FA_WRITE;
        break;
    default: // anything else considered as error
        emmc_fs_dbgex_set("emmc_fs_f_stat errored out");
        return false;
        break;
    }

    // open
    ExecuteCheck_OKEMMC_SIMPLE(f_open(&fhandle, path_buff, fopenmodes));

    // for "touch" file, all three params must be set to NULL and zero
    if ( !(offset == 0 && buff == NULL && target_len == 0 && processed_len == NULL) )
    {
        // FatFs always requires a byte counter, even when our caller does not.
        UINT written = 0;
        ExecuteCheck_OKEMMC_ADVANCED(f_lseek(&fhandle, offset), EC_res == FR_OK, {
            f_close(&fhandle);
            return false;
        });
        ExecuteCheck_OKEMMC_ADVANCED(f_write(&fhandle, buff, target_len, &written), EC_res == FR_OK, {
            f_close(&fhandle);
            return false;
        });
        if ( processed_len )
            *processed_len = written;
    }

    // close
    ExecuteCheck_OKEMMC_SIMPLE(f_close(&fhandle));

    return true;
}

bool emmc_fs_file_touch(const char* path_buff)
{
    return emmc_fs_file_write(path_buff, 0, NULL, 0, NULL, false, true);
}

bool emmc_fs_file_delete(const char* path_buff)
{
    // status update
    OKEMMC_DBG_STATUS_SETUP();

    FILINFO finfo;

    if ( !emmc_wrapper_status.is_inited )
        return false;

    // check path exist
    switch ( emmc_fs_f_stat(path_buff, &finfo) )
    {
    case FR_OK:                          // exists, remove it
        if ( !(finfo.fattrib & AM_DIR) ) // make sure it's not a directory
        {
            // remove readonly attribute if exists
            if ( finfo.fattrib & AM_RDO )
            {
                ExecuteCheck_OKEMMC_SIMPLE(f_chmod(path_buff, 0, AM_RDO));
            }

            // remove item
            ExecuteCheck_OKEMMC_SIMPLE(f_unlink(path_buff));

            // return
            return true;
        }
        else
        {
            return false;
        }
        break;
    case FR_NO_FILE: // considered as success since we removing it anyways
        return true;
        break;
    default: // anything else considered as error
        return false;
        break;
    }
}

// dir

bool emmc_fs_dir_list_internal(
    char* path_buff_internal, char* list_subdirs_buff, uint32_t list_subdirs_len, char* list_files_buff,
    uint32_t list_files_len, uint32_t depth
)
{
    emmc_fs_dbgex_clr();

    // status update
    OKEMMC_DBG_STATUS_SETUP();

    FILINFO finfo;
    DIR dir;

    // make sure path exists
    emmc_fs_dbgex_set("check path");
    if ( !emmc_fs_path_exist(path_buff_internal) )
        return false;
    emmc_fs_dbgex_set("path exits");

    // open and walk through
    if ( !emmc_fs_dir_result_ok(f_opendir(&dir, path_buff_internal), "f_opendir") )
        return false;
    emmc_fs_dbgex_set("opendir");
    size_t i = strlen(path_buff_internal);
    for ( ;; )
    {
        // read next file
        if ( !emmc_fs_dir_result_ok(f_readdir(&dir, &finfo), "f_readdir") )
            return emmc_fs_dir_close_on_failure(&dir);

        // if empty, no more files
        if ( finfo.fname[0] == 0 )
            break;

        // if current dir, skip
        if ( strcmp(finfo.fname, ".") == 0 || strcmp(finfo.fname, "..") == 0 )
            continue;

        // get full path
        if ( !emmc_fs_path_append(path_buff_internal, i, i != 2, finfo.fname) )
        {
            emmc_fs_dbgex_set("path length overflow");
            return emmc_fs_dir_close_on_failure(&dir);
        }

        // if is dir
        if ( finfo.fattrib & AM_DIR )
        {
            // check length
            if ( strlen(list_subdirs_buff) + strlen(path_buff_internal) + 2 > list_subdirs_len )
            {
                path_buff_internal[i] = '\0';
                emmc_fs_dbgex_set("list_subdirs_len overflow");
                return emmc_fs_dir_close_on_failure(&dir);
            }

            // append to the list
            strcat(list_subdirs_buff, path_buff_internal);
            // use \n as seprater
            strcat(list_subdirs_buff, "\n");
            // self invoke
            // Root is depth zero, and only 16 child directories may be entered.
            if ( depth >= EMMC_FS_MAX_DIR_DEPTH )
            {
                path_buff_internal[i] = '\0';
                emmc_fs_dbgex_set("directory depth overflow");
                return emmc_fs_dir_close_on_failure(&dir);
            }
            if ( !emmc_fs_dir_list_internal(
                     path_buff_internal, list_subdirs_buff, list_subdirs_len, list_files_buff, list_files_len,
                     depth + 1
                 ) )
            {
                path_buff_internal[i] = '\0';
                return emmc_fs_dir_close_on_failure(&dir);
            }
        }
        else
        {
            // check length
            if ( strlen(list_files_buff) + strlen(path_buff_internal) + 2 > list_files_len )
            {
                path_buff_internal[i] = '\0';
                emmc_fs_dbgex_set("list_files_len overflow");
                return emmc_fs_dir_close_on_failure(&dir);
            }

            // append to the list
            strcat(list_files_buff, path_buff_internal);
            // use \n as seprater
            strcat(list_files_buff, "\n");
        }

        // reset path
        path_buff_internal[i] = '\0';
    }
    if ( !emmc_fs_dir_result_ok(f_closedir(&dir), "f_closedir") )
        return false;

    // no error, all done
    emmc_fs_dbgex_set("done");
    return true;
}

bool emmc_fs_dir_list(
    const char* path_buff, char* list_subdirs_buff, uint32_t list_subdirs_len, char* list_files_buff,
    uint32_t list_files_len
)
{
    // status update
    OKEMMC_DBG_STATUS_SETUP();

    if ( !emmc_wrapper_status.is_inited )
        return false;

    // copy path to non-const buffer
    char path_buff_internal[EMMC_FS_PATH_CAPACITY];
    if ( !emmc_fs_path_copy(path_buff_internal, path_buff) || list_subdirs_len == 0 || list_files_len == 0 )
        return false;

    // clear buffers
    memset(list_subdirs_buff, '\0', list_subdirs_len);
    memset(list_files_buff, '\0', list_files_len);

    return emmc_fs_dir_list_internal(
        path_buff_internal, list_subdirs_buff, list_subdirs_len, list_files_buff, list_files_len, 0
    );
}

bool emmc_fs_dir_create_internal(char* path_buff_internal)
{
    // status update
    OKEMMC_DBG_STATUS_SETUP();

    FILINFO finfo;

    // check path exist
    switch ( emmc_fs_f_stat(path_buff_internal, &finfo) )
    {
    case FR_OK:
        // if path exists and is a directory, considered as success since we creating it anyways
        if ( finfo.fattrib & AM_DIR )
            return true;
        // if path exixts but is not a directory, considered as error
        else
            return false;
        break;
    case FR_NO_FILE: // if path not exists, create it
        ExecuteCheck_OKEMMC_SIMPLE(f_mkdir(path_buff_internal));
        break;
    default: // anything else considered as error
        return false;
        break;
    }

    // no error, all done
    return true;
}

bool emmc_fs_dir_make(const char* path_buff)
{
    // status update
    OKEMMC_DBG_STATUS_SETUP();

    if ( !emmc_wrapper_status.is_inited )
        return false;

    // vars
    char* token;

    char path_buff_creating[EMMC_FS_PATH_CAPACITY];
    memset(path_buff_creating, '\0', sizeof(path_buff_creating));

    char path_buff_reamining[EMMC_FS_PATH_CAPACITY];
    if ( !emmc_fs_path_copy(path_buff_reamining, path_buff) )
        return false;

    // Count FatFs path components before creating any prefix. The volume
    // designator is not a directory, with or without a slash after it.
    const char* component = path_buff_reamining;
    if ( component[1] == ':' )
        component += 2;
    uint32_t depth = 0;
    while ( *component )
    {
        component += strspn(component, "/\\");
        if ( !*component )
            break;
        if ( ++depth > EMMC_FS_MAX_DIR_DEPTH )
        {
            emmc_fs_dbgex_set("directory depth overflow");
            return false;
        }
        component += strcspn(component, "/\\");
    }

    // create it recursively
    while ( true )
    {
        // get next chunk
        if ( strlen(path_buff_creating) == 0 )
            // first time call
            token = strtok(path_buff_reamining, "/");
        else
            // following call
            token = strtok(NULL, "/");

        // no more chunk, break
        if ( token == NULL )
            break;

        // append a separator before each non-root component. f_mkdir does not
        // accept a trailing separator, so do not add one after the component.
        size_t path_len = strlen(path_buff_creating);
        bool add_separator = path_len > 0 && path_buff_creating[path_len - 1] != '/';
        if ( !emmc_fs_path_append(path_buff_creating, path_len, add_separator, token) )
            return false;

        // create path
        if ( !emmc_fs_dir_create_internal(path_buff_creating) )
            return false;
    }

    // test and make sure target path created
    FILINFO finfo;
    ExecuteCheck_OKEMMC_SIMPLE(emmc_fs_f_stat(path_buff, &finfo));
    if ( finfo.fattrib & AM_DIR )
        return true;
    else
        return false;
}

static bool emmc_fs_dir_delete_internal(char* path_buff_internal, uint32_t depth, bool remove_entries)
{
    // status update
    OKEMMC_DBG_STATUS_SETUP();

    FILINFO finfo;
    DIR dir;

    // check path exist
    switch ( emmc_fs_f_stat(path_buff_internal, &finfo) )
    {
    case FR_OK:                       // do nothing
        if ( finfo.fattrib & AM_DIR ) // make sure it's a directory to begin with
        {
            break;
        }
        else
        {
            return false;
        }
    case FR_NO_FILE: // considered as success since we removing it anyways
        return true;
        break;
    default: // anything else considered as error
        return false;
        break;
    }

    // open and walk through
    if ( !emmc_fs_dir_result_ok(f_opendir(&dir, path_buff_internal), "f_opendir") )
        return false;
    size_t i = strlen(path_buff_internal);
    for ( ;; )
    {
        // read next file
        if ( !emmc_fs_dir_result_ok(f_readdir(&dir, &finfo), "f_readdir") )
            return emmc_fs_dir_close_on_failure(&dir);

        // if empty, no more files
        if ( finfo.fname[0] == 0 )
            break;

        // if current dir, skip
        if ( strcmp(finfo.fname, ".") == 0 || strcmp(finfo.fname, "..") == 0 )
            continue;

        // get full path
        if ( !emmc_fs_path_append(path_buff_internal, i, true, finfo.fname) )
            return emmc_fs_dir_close_on_failure(&dir);

        // remove readonly attribute
        if ( remove_entries && !emmc_fs_dir_result_ok(f_chmod(path_buff_internal, 0, AM_RDO), "f_chmod") )
        {
            path_buff_internal[i] = '\0';
            return emmc_fs_dir_close_on_failure(&dir);
        }

        // if is dir
        if ( finfo.fattrib & AM_DIR )
        {
            // self invoke
            if ( depth >= EMMC_FS_MAX_DIR_DEPTH )
            {
                path_buff_internal[i] = '\0';
                emmc_fs_dbgex_set("directory depth overflow");
                return emmc_fs_dir_close_on_failure(&dir);
            }
            if ( !emmc_fs_dir_delete_internal(path_buff_internal, depth + 1, remove_entries) )
            {
                path_buff_internal[i] = '\0';
                return emmc_fs_dir_close_on_failure(&dir);
            }
        }
        // if is file
        else if ( remove_entries )
        {
            // delete directly
            if ( !emmc_fs_dir_result_ok(f_unlink(path_buff_internal), "f_unlink") )
            {
                path_buff_internal[i] = '\0';
                return emmc_fs_dir_close_on_failure(&dir);
            }
        }

        // reset path
        path_buff_internal[i] = '\0';
    }
    if ( !emmc_fs_dir_result_ok(f_closedir(&dir), "f_closedir") )
        return false;

    // delete dir
    if ( remove_entries && !emmc_fs_dir_result_ok(f_unlink(path_buff_internal), "f_unlink") )
        return false;

    // no error, all done
    return true;
}

bool emmc_fs_dir_delete(const char* path_buff)
{
    // status update
    OKEMMC_DBG_STATUS_SETUP();

    if ( !emmc_wrapper_status.is_inited )
        return false;

    // copy path to non-const buffer
    char path_buff_internal[EMMC_FS_PATH_CAPACITY];
    if ( !emmc_fs_path_copy(path_buff_internal, path_buff) )
        return false;

    // Reject pre-existing over-depth or over-length trees before changing attributes or deleting files.
    return emmc_fs_dir_delete_internal(path_buff_internal, 0, false) &&
           emmc_fs_dir_delete_internal(path_buff_internal, 0, true);
}
