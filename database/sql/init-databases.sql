/*
  NEXUS ORIGIN - SQL Server 2022 Database & Principal Initialization (Idempotent)

  Security & Escaping Policy:
  - No credentials are hardcoded in this script.
  - Passwords are passed from the sql-init container as UTF-16LE hex literals
    (0x... matching ^0x[0-9a-f]+$) via *_PASSWORD_HEX SQLCMD variables.
    This prevents unsafe raw SQLCMD string interpolation (e.g. N'$(PASS)')
    from breaking or injecting SQL on quotes, '$', '(', ')', or semicolons.
  - Each hex literal is decoded via CONVERT(NVARCHAR(128), VARBINARY(256)),
    validated for length bounds (8..128 chars), and quoted via QUOTENAME(..., N'''')
    inside allowlist-validated dynamic SQL.
  - Password Policy (for .env): 16-64 characters (SQL Server allows 8-128),
    containing uppercase, lowercase, and digits (plus symbols as needed).
    URL-encode any special characters before placing them in *_DATABASE_URL.
  - All database and principal identifiers are fixed and validated against an
    explicit allowlist; no identifiers are derived from untrusted input.
  - Idempotent: existing databases and existing login passwords are NOT dropped
    or overwritten on re-runs. Missing users, role memberships, default DBs,
    or permissions are repaired non-destructively.
*/

SET NOCOUNT ON;
SET XACT_ABORT ON;
SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
GO

IF OBJECT_ID(N'tempdb..#ProvisionServiceDatabase') IS NOT NULL
    DROP PROCEDURE #ProvisionServiceDatabase;
GO

CREATE PROCEDURE #ProvisionServiceDatabase
    @DatabaseName         SYSNAME,
    @MigratorLogin        SYSNAME,
    @RuntimeLogin         SYSNAME,
    @MigratorPasswordHex  VARBINARY(256),
    @RuntimePasswordHex   VARBINARY(256)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    SET QUOTED_IDENTIFIER ON;
    SET ANSI_NULLS ON;

    IF NOT (
        (@DatabaseName = N'nexus_identity'    AND @MigratorLogin = N'nexus_identity_migrator'    AND @RuntimeLogin = N'nexus_identity_app') OR
        (@DatabaseName = N'nexus_supplier'    AND @MigratorLogin = N'nexus_supplier_migrator'    AND @RuntimeLogin = N'nexus_supplier_app') OR
        (@DatabaseName = N'nexus_procurement' AND @MigratorLogin = N'nexus_procurement_migrator' AND @RuntimeLogin = N'nexus_procurement_app') OR
        (@DatabaseName = N'nexus_document'    AND @MigratorLogin = N'nexus_document_migrator'    AND @RuntimeLogin = N'nexus_document_app') OR
        (@DatabaseName = N'nexus_shipment'    AND @MigratorLogin = N'nexus_shipment_migrator'    AND @RuntimeLogin = N'nexus_shipment_app') OR
        (@DatabaseName = N'nexus_inventory'   AND @MigratorLogin = N'nexus_inventory_migrator'   AND @RuntimeLogin = N'nexus_inventory_app') OR
        (@DatabaseName = N'nexus_risk'        AND @MigratorLogin = N'nexus_risk_migrator'        AND @RuntimeLogin = N'nexus_risk_app') OR
        (@DatabaseName = N'nexus_ai'          AND @MigratorLogin = N'nexus_ai_migrator'          AND @RuntimeLogin = N'nexus_ai_app')
    )
    BEGIN
        THROW 50001, N'Invalid or unrecognized service database or principal identifier.', 1;
    END;

    IF @MigratorPasswordHex IS NULL
       OR DATALENGTH(@MigratorPasswordHex) < 16
       OR DATALENGTH(@MigratorPasswordHex) > 256
       OR (DATALENGTH(@MigratorPasswordHex) % 2) <> 0
    BEGIN
        THROW 50002, N'Invalid migrator password payload length or UTF-16LE encoding.', 1;
    END;

    IF @RuntimePasswordHex IS NULL
       OR DATALENGTH(@RuntimePasswordHex) < 16
       OR DATALENGTH(@RuntimePasswordHex) > 256
       OR (DATALENGTH(@RuntimePasswordHex) % 2) <> 0
    BEGIN
        THROW 50003, N'Invalid runtime password payload length or UTF-16LE encoding.', 1;
    END;

    DECLARE @MigratorPassword NVARCHAR(128) = CONVERT(NVARCHAR(128), @MigratorPasswordHex);
    DECLARE @RuntimePassword  NVARCHAR(128) = CONVERT(NVARCHAR(128), @RuntimePasswordHex);

    IF LEN(@MigratorPassword) < 8 OR LEN(@RuntimePassword) < 8
    BEGIN
        THROW 50004, N'Passwords must be at least 8 characters.', 1;
    END;

    DECLARE @DbQuoted       NVARCHAR(258) = QUOTENAME(@DatabaseName);
    DECLARE @MigratorQuoted NVARCHAR(258) = QUOTENAME(@MigratorLogin);
    DECLARE @RuntimeQuoted  NVARCHAR(258) = QUOTENAME(@RuntimeLogin);
    DECLARE @Sql            NVARCHAR(MAX);

    -- 1. Create database if it does not already exist, and enforce isolation options
    IF DB_ID(@DatabaseName) IS NULL
    BEGIN
        SET @Sql = N'CREATE DATABASE ' + @DbQuoted + N';';
        EXEC sys.sp_executesql @Sql;
        PRINT N'Created database ' + @DbQuoted + N'.';
    END;

    IF EXISTS (SELECT 1 FROM sys.databases WHERE name = @DatabaseName AND is_db_chaining_on = 1)
    BEGIN
        SET @Sql = N'ALTER DATABASE ' + @DbQuoted + N' SET DB_CHAINING OFF;';
        EXEC sys.sp_executesql @Sql;
        PRINT N'WARNING: Disabled DB_CHAINING on ' + @DbQuoted + N'.';
    END;

    IF EXISTS (SELECT 1 FROM sys.databases WHERE name = @DatabaseName AND is_trustworthy_on = 1)
    BEGIN
        SET @Sql = N'ALTER DATABASE ' + @DbQuoted + N' SET TRUSTWORTHY OFF;';
        EXEC sys.sp_executesql @Sql;
        PRINT N'WARNING: Disabled TRUSTWORTHY on ' + @DbQuoted + N'.';
    END;

    -- 2. Create migrator login if missing; otherwise ensure DEFAULT_DATABASE without resetting password
    IF NOT EXISTS (SELECT 1 FROM sys.server_principals WHERE name = @MigratorLogin)
    BEGIN
        SET @Sql = N'CREATE LOGIN ' + @MigratorQuoted
                 + N' WITH PASSWORD = N' + QUOTENAME(@MigratorPassword, N'''')
                 + N', DEFAULT_DATABASE = ' + @DbQuoted
                 + N', CHECK_EXPIRATION = OFF, CHECK_POLICY = ON;';
        EXEC sys.sp_executesql @Sql;
        PRINT N'Created login ' + @MigratorQuoted + N'.';
    END
    ELSE IF EXISTS (
        SELECT 1
        FROM sys.server_principals
        WHERE name = @MigratorLogin
          AND (default_database_name IS NULL OR default_database_name <> @DatabaseName)
    )
    BEGIN
        SET @Sql = N'ALTER LOGIN ' + @MigratorQuoted + N' WITH DEFAULT_DATABASE = ' + @DbQuoted + N';';
        EXEC sys.sp_executesql @Sql;
    END;

    -- 3. Create runtime login if missing; otherwise ensure DEFAULT_DATABASE without resetting password
    IF NOT EXISTS (SELECT 1 FROM sys.server_principals WHERE name = @RuntimeLogin)
    BEGIN
        SET @Sql = N'CREATE LOGIN ' + @RuntimeQuoted
                 + N' WITH PASSWORD = N' + QUOTENAME(@RuntimePassword, N'''')
                 + N', DEFAULT_DATABASE = ' + @DbQuoted
                 + N', CHECK_EXPIRATION = OFF, CHECK_POLICY = ON;';
        EXEC sys.sp_executesql @Sql;
        PRINT N'Created login ' + @RuntimeQuoted + N'.';
    END
    ELSE IF EXISTS (
        SELECT 1
        FROM sys.server_principals
        WHERE name = @RuntimeLogin
          AND (default_database_name IS NULL OR default_database_name <> @DatabaseName)
    )
    BEGIN
        SET @Sql = N'ALTER LOGIN ' + @RuntimeQuoted + N' WITH DEFAULT_DATABASE = ' + @DbQuoted + N';';
        EXEC sys.sp_executesql @Sql;
    END;

    -- 3b. Remove any unexpected fixed server roles or excessive server-level grants
    DECLARE @ExcessServerSql NVARCHAR(MAX) = N'';
    SELECT @ExcessServerSql = @ExcessServerSql
         + N'ALTER SERVER ROLE ' + QUOTENAME(rp.name) + N' DROP MEMBER ' + QUOTENAME(mp.name) + N';'
         + N'PRINT N''WARNING: Removed unexpected server role ' + REPLACE(rp.name, N'''', N'''''') + N' from ' + REPLACE(mp.name, N'''', N'''''') + N'.'';'
    FROM sys.server_role_members AS srm
    JOIN sys.server_principals AS rp ON srm.role_principal_id = rp.principal_id
    JOIN sys.server_principals AS mp ON srm.member_principal_id = mp.principal_id
    WHERE mp.name IN (@MigratorLogin, @RuntimeLogin)
      AND rp.type = 'R';

    IF LEN(@ExcessServerSql) > 0
        EXEC sys.sp_executesql @ExcessServerSql;

    DECLARE @ExcessServerPermSql NVARCHAR(MAX) = N'';
    SELECT @ExcessServerPermSql = @ExcessServerPermSql
         + N'REVOKE ' + p.permission_name + N' FROM ' + QUOTENAME(pr.name) + N' CASCADE;'
         + N'PRINT N''WARNING: Revoked unexpected server permission ' + REPLACE(p.permission_name, N'''', N'''''') + N' from ' + REPLACE(pr.name, N'''', N'''''') + N'.'';'
    FROM sys.server_permissions AS p
    JOIN sys.server_principals AS pr ON p.grantee_principal_id = pr.principal_id
    WHERE pr.name IN (@MigratorLogin, @RuntimeLogin)
      AND p.class = 100
      AND p.state IN ('G', 'W')
      AND p.permission_name NOT IN (N'CONNECT SQL');

    IF LEN(@ExcessServerPermSql) > 0
        EXEC sys.sp_executesql @ExcessServerPermSql;

    -- 4. Map database users and enforce least-privilege roles strictly inside the target database
    DECLARE @DbExec NVARCHAR(300) = @DbQuoted + N'.sys.sp_executesql';
    DECLARE @DbParams NVARCHAR(100) = N'@pMigratorLogin SYSNAME, @pRuntimeLogin SYSNAME';

    -- 4a. Ensure database users exist with matching login SID and default dbo schema, and revoke guest CONNECT
    SET @Sql = CAST(N'' AS NVARCHAR(MAX)) + N'
    IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = @pMigratorLogin)
    BEGIN
        DECLARE @CreateMig NVARCHAR(MAX) = N''CREATE USER '' + QUOTENAME(@pMigratorLogin) + N'' FOR LOGIN '' + QUOTENAME(@pMigratorLogin) + N'' WITH DEFAULT_SCHEMA = [dbo];'';
        EXEC sys.sp_executesql @CreateMig;
    END
    ELSE IF EXISTS (
        SELECT 1
        FROM sys.database_principals
        WHERE name = @pMigratorLogin
          AND (sid IS NULL OR sid <> SUSER_SID(@pMigratorLogin) OR default_schema_name IS NULL OR default_schema_name <> N''dbo'')
    )
    BEGIN
        DECLARE @FixMig NVARCHAR(MAX) = N''ALTER USER '' + QUOTENAME(@pMigratorLogin) + N'' WITH LOGIN = '' + QUOTENAME(@pMigratorLogin) + N'', DEFAULT_SCHEMA = [dbo];'';
        EXEC sys.sp_executesql @FixMig;
    END;

    IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = @pRuntimeLogin)
    BEGIN
        DECLARE @CreateApp NVARCHAR(MAX) = N''CREATE USER '' + QUOTENAME(@pRuntimeLogin) + N'' FOR LOGIN '' + QUOTENAME(@pRuntimeLogin) + N'' WITH DEFAULT_SCHEMA = [dbo];'';
        EXEC sys.sp_executesql @CreateApp;
    END
    ELSE IF EXISTS (
        SELECT 1
        FROM sys.database_principals
        WHERE name = @pRuntimeLogin
          AND (sid IS NULL OR sid <> SUSER_SID(@pRuntimeLogin) OR default_schema_name IS NULL OR default_schema_name <> N''dbo'')
    )
    BEGIN
        DECLARE @FixApp NVARCHAR(MAX) = N''ALTER USER '' + QUOTENAME(@pRuntimeLogin) + N'' WITH LOGIN = '' + QUOTENAME(@pRuntimeLogin) + N'', DEFAULT_SCHEMA = [dbo];'';
        EXEC sys.sp_executesql @FixApp;
    END;

    IF EXISTS (
        SELECT 1
        FROM sys.database_permissions AS p
        JOIN sys.database_principals AS pr ON p.grantee_principal_id = pr.principal_id
        WHERE pr.name = N''guest''
          AND p.permission_name = N''CONNECT''
          AND p.state IN (''G'', ''W'')
    )
    BEGIN
        REVOKE CONNECT FROM [guest];
    END;
    ';
    EXEC @DbExec @Sql, @DbParams, @pMigratorLogin = @MigratorLogin, @pRuntimeLogin = @RuntimeLogin;

    -- 4b. Remove any stray sibling nexus_* users mapped to this database
    SET @Sql = CAST(N'' AS NVARCHAR(MAX)) + N'
    DECLARE @StrayUserSql NVARCHAR(MAX) = N'''';
    SELECT @StrayUserSql = @StrayUserSql
         + CASE
             WHEN EXISTS (SELECT 1 FROM sys.schemas AS s WHERE s.principal_id = dp.principal_id)
               OR EXISTS (SELECT 1 FROM sys.objects AS o WHERE o.principal_id = dp.principal_id)
             THEN N''REVOKE CONNECT FROM '' + QUOTENAME(dp.name) + N''; PRINT N'' + QUOTENAME(N''WARNING: Revoked CONNECT from stray schema-owning user '' + dp.name, N'''''''') + N'';''
             ELSE N''DROP USER '' + QUOTENAME(dp.name) + N''; PRINT N'' + QUOTENAME(N''WARNING: Dropped stray sibling user '' + dp.name, N'''''''') + N'';''
           END
    FROM sys.database_principals AS dp
    WHERE dp.type IN (''S'', ''U'', ''G'')
      AND dp.name LIKE N''nexus_%''
      AND dp.name NOT IN (@pMigratorLogin, @pRuntimeLogin);

    IF LEN(@StrayUserSql) > 0
        EXEC sys.sp_executesql @StrayUserSql;
    ';
    EXEC @DbExec @Sql, @DbParams, @pMigratorLogin = @MigratorLogin, @pRuntimeLogin = @RuntimeLogin;

    -- 4c. Enforce exact role memberships and permissions (grant missing, revoke excessive)
    SET @Sql = CAST(N'' AS NVARCHAR(MAX)) + N'
    IF ISNULL(IS_ROLEMEMBER(N''db_ddladmin'', @pMigratorLogin), 0) <> 1
    BEGIN
        DECLARE @AddMigDdl NVARCHAR(MAX) = N''ALTER ROLE [db_ddladmin] ADD MEMBER '' + QUOTENAME(@pMigratorLogin) + N'';'';
        EXEC sys.sp_executesql @AddMigDdl;
    END;
    IF ISNULL(IS_ROLEMEMBER(N''db_datareader'', @pMigratorLogin), 0) <> 1
    BEGIN
        DECLARE @AddMigRead NVARCHAR(MAX) = N''ALTER ROLE [db_datareader] ADD MEMBER '' + QUOTENAME(@pMigratorLogin) + N'';'';
        EXEC sys.sp_executesql @AddMigRead;
    END;
    IF ISNULL(IS_ROLEMEMBER(N''db_datawriter'', @pMigratorLogin), 0) <> 1
    BEGIN
        DECLARE @AddMigWrite NVARCHAR(MAX) = N''ALTER ROLE [db_datawriter] ADD MEMBER '' + QUOTENAME(@pMigratorLogin) + N'';'';
        EXEC sys.sp_executesql @AddMigWrite;
    END;

    IF ISNULL(IS_ROLEMEMBER(N''db_datareader'', @pRuntimeLogin), 0) <> 1
    BEGIN
        DECLARE @AddAppRead NVARCHAR(MAX) = N''ALTER ROLE [db_datareader] ADD MEMBER '' + QUOTENAME(@pRuntimeLogin) + N'';'';
        EXEC sys.sp_executesql @AddAppRead;
    END;
    IF ISNULL(IS_ROLEMEMBER(N''db_datawriter'', @pRuntimeLogin), 0) <> 1
    BEGIN
        DECLARE @AddAppWrite NVARCHAR(MAX) = N''ALTER ROLE [db_datawriter] ADD MEMBER '' + QUOTENAME(@pRuntimeLogin) + N'';'';
        EXEC sys.sp_executesql @AddAppWrite;
    END;

    IF NOT EXISTS (
        SELECT 1
        FROM sys.database_permissions AS p
        JOIN sys.database_principals AS pr ON p.grantee_principal_id = pr.principal_id
        WHERE pr.name = @pRuntimeLogin
          AND p.class = 0
          AND p.permission_name = N''EXECUTE''
          AND p.state IN (''G'', ''W'')
    )
    BEGIN
        DECLARE @GrantExec NVARCHAR(MAX) = N''GRANT EXECUTE TO '' + QUOTENAME(@pRuntimeLogin) + N'';'';
        EXEC sys.sp_executesql @GrantExec;
    END;

    DECLARE @ExcessRoleSql NVARCHAR(MAX) = N'''';
    SELECT @ExcessRoleSql = @ExcessRoleSql
         + N''ALTER ROLE '' + QUOTENAME(rp.name) + N'' DROP MEMBER '' + QUOTENAME(mp.name) + N'';''
         + N''PRINT N'' + QUOTENAME(N''WARNING: Removed unexpected role '' + rp.name + N'' from '' + mp.name, N'''''''') + N'';''
    FROM sys.database_role_members AS drm
    JOIN sys.database_principals AS rp ON drm.role_principal_id = rp.principal_id
    JOIN sys.database_principals AS mp ON drm.member_principal_id = mp.principal_id
    WHERE (mp.name = @pMigratorLogin AND rp.name NOT IN (N''db_ddladmin'', N''db_datareader'', N''db_datawriter''))
       OR (mp.name = @pRuntimeLogin  AND rp.name NOT IN (N''db_datareader'', N''db_datawriter''));

    IF LEN(@ExcessRoleSql) > 0
        EXEC sys.sp_executesql @ExcessRoleSql;

    DECLARE @ExcessDbPermSql NVARCHAR(MAX) = N'''';
    SELECT @ExcessDbPermSql = @ExcessDbPermSql
         + N''REVOKE '' + p.permission_name + N'' FROM '' + QUOTENAME(pr.name) + N'' CASCADE;''
         + N''PRINT N'' + QUOTENAME(N''WARNING: Revoked unexpected database permission '' + p.permission_name + N'' from '' + pr.name, N'''''''') + N'';''
    FROM sys.database_permissions AS p
    JOIN sys.database_principals AS pr ON p.grantee_principal_id = pr.principal_id
    WHERE p.class = 0
      AND p.state IN (''G'', ''W'')
      AND (
            (pr.name = @pMigratorLogin AND p.permission_name NOT IN (N''CONNECT''))
         OR (pr.name = @pRuntimeLogin  AND p.permission_name NOT IN (N''CONNECT'', N''EXECUTE''))
      );

    IF LEN(@ExcessDbPermSql) > 0
        EXEC sys.sp_executesql @ExcessDbPermSql;
    ';
    EXEC @DbExec @Sql, @DbParams, @pMigratorLogin = @MigratorLogin, @pRuntimeLogin = @RuntimeLogin;

    PRINT N'Ensured database ' + @DbQuoted + N' and principals ' + @MigratorQuoted + N', ' + @RuntimeQuoted + N'.';
END;
GO

EXEC #ProvisionServiceDatabase
    @DatabaseName        = N'nexus_identity',
    @MigratorLogin       = N'nexus_identity_migrator',
    @RuntimeLogin        = N'nexus_identity_app',
    @MigratorPasswordHex = $(IDENTITY_MIGRATOR_PASSWORD_HEX),
    @RuntimePasswordHex  = $(IDENTITY_APP_PASSWORD_HEX);

EXEC #ProvisionServiceDatabase
    @DatabaseName        = N'nexus_supplier',
    @MigratorLogin       = N'nexus_supplier_migrator',
    @RuntimeLogin        = N'nexus_supplier_app',
    @MigratorPasswordHex = $(SUPPLIER_MIGRATOR_PASSWORD_HEX),
    @RuntimePasswordHex  = $(SUPPLIER_APP_PASSWORD_HEX);

EXEC #ProvisionServiceDatabase
    @DatabaseName        = N'nexus_procurement',
    @MigratorLogin       = N'nexus_procurement_migrator',
    @RuntimeLogin        = N'nexus_procurement_app',
    @MigratorPasswordHex = $(PROCUREMENT_MIGRATOR_PASSWORD_HEX),
    @RuntimePasswordHex  = $(PROCUREMENT_APP_PASSWORD_HEX);

EXEC #ProvisionServiceDatabase
    @DatabaseName        = N'nexus_document',
    @MigratorLogin       = N'nexus_document_migrator',
    @RuntimeLogin        = N'nexus_document_app',
    @MigratorPasswordHex = $(DOCUMENT_MIGRATOR_PASSWORD_HEX),
    @RuntimePasswordHex  = $(DOCUMENT_APP_PASSWORD_HEX);

EXEC #ProvisionServiceDatabase
    @DatabaseName        = N'nexus_shipment',
    @MigratorLogin       = N'nexus_shipment_migrator',
    @RuntimeLogin        = N'nexus_shipment_app',
    @MigratorPasswordHex = $(SHIPMENT_MIGRATOR_PASSWORD_HEX),
    @RuntimePasswordHex  = $(SHIPMENT_APP_PASSWORD_HEX);

EXEC #ProvisionServiceDatabase
    @DatabaseName        = N'nexus_inventory',
    @MigratorLogin       = N'nexus_inventory_migrator',
    @RuntimeLogin        = N'nexus_inventory_app',
    @MigratorPasswordHex = $(INVENTORY_MIGRATOR_PASSWORD_HEX),
    @RuntimePasswordHex  = $(INVENTORY_APP_PASSWORD_HEX);

EXEC #ProvisionServiceDatabase
    @DatabaseName        = N'nexus_risk',
    @MigratorLogin       = N'nexus_risk_migrator',
    @RuntimeLogin        = N'nexus_risk_app',
    @MigratorPasswordHex = $(RISK_MIGRATOR_PASSWORD_HEX),
    @RuntimePasswordHex  = $(RISK_APP_PASSWORD_HEX);

EXEC #ProvisionServiceDatabase
    @DatabaseName        = N'nexus_ai',
    @MigratorLogin       = N'nexus_ai_migrator',
    @RuntimeLogin        = N'nexus_ai_app',
    @MigratorPasswordHex = $(AI_MIGRATOR_PASSWORD_HEX),
    @RuntimePasswordHex  = $(AI_APP_PASSWORD_HEX);
GO

DROP PROCEDURE #ProvisionServiceDatabase;
GO
