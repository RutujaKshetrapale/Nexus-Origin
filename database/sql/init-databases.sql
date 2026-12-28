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

    -- 1. Create database if it does not already exist
    IF DB_ID(@DatabaseName) IS NULL
    BEGIN
        SET @Sql = N'CREATE DATABASE ' + @DbQuoted + N';';
        EXEC sys.sp_executesql @Sql;
        PRINT N'Created database ' + @DbQuoted + N'.';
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

    -- 4. Map database users and grant least-privilege roles strictly inside the target database
    DECLARE @MigratorQuotedSql NVARCHAR(516) = REPLACE(@MigratorQuoted, N'''', N'''''');
    DECLARE @RuntimeQuotedSql  NVARCHAR(516) = REPLACE(@RuntimeQuoted, N'''', N'''''');

    SET @Sql = N'
    USE ' + @DbQuoted + N';

    IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = @pMigratorLogin)
    BEGIN
        EXEC(N''CREATE USER ' + @MigratorQuotedSql + N' FOR LOGIN ' + @MigratorQuotedSql + N' WITH DEFAULT_SCHEMA = [dbo];'');
    END
    ELSE IF EXISTS (
        SELECT 1
        FROM sys.database_principals
        WHERE name = @pMigratorLogin
          AND (sid IS NULL OR sid <> SUSER_SID(@pMigratorLogin) OR default_schema_name IS NULL OR default_schema_name <> N''dbo'')
    )
    BEGIN
        EXEC(N''ALTER USER ' + @MigratorQuotedSql + N' WITH LOGIN = ' + @MigratorQuotedSql + N', DEFAULT_SCHEMA = [dbo];'');
    END;

    IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = @pRuntimeLogin)
    BEGIN
        EXEC(N''CREATE USER ' + @RuntimeQuotedSql + N' FOR LOGIN ' + @RuntimeQuotedSql + N' WITH DEFAULT_SCHEMA = [dbo];'');
    END
    ELSE IF EXISTS (
        SELECT 1
        FROM sys.database_principals
        WHERE name = @pRuntimeLogin
          AND (sid IS NULL OR sid <> SUSER_SID(@pRuntimeLogin) OR default_schema_name IS NULL OR default_schema_name <> N''dbo'')
    )
    BEGIN
        EXEC(N''ALTER USER ' + @RuntimeQuotedSql + N' WITH LOGIN = ' + @RuntimeQuotedSql + N', DEFAULT_SCHEMA = [dbo];'');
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

    -- Migrator permissions: schema DDL + data read/write (no db_owner)
    IF ISNULL(IS_ROLEMEMBER(N''db_ddladmin'', @pMigratorLogin), 0) <> 1
        EXEC(N''ALTER ROLE [db_ddladmin] ADD MEMBER ' + @MigratorQuotedSql + N';'');
    IF ISNULL(IS_ROLEMEMBER(N''db_datareader'', @pMigratorLogin), 0) <> 1
        EXEC(N''ALTER ROLE [db_datareader] ADD MEMBER ' + @MigratorQuotedSql + N';'');
    IF ISNULL(IS_ROLEMEMBER(N''db_datawriter'', @pMigratorLogin), 0) <> 1
        EXEC(N''ALTER ROLE [db_datawriter] ADD MEMBER ' + @MigratorQuotedSql + N';'');

    -- Runtime permissions: data read/write + EXECUTE only (zero DDL / admin)
    IF ISNULL(IS_ROLEMEMBER(N''db_datareader'', @pRuntimeLogin), 0) <> 1
        EXEC(N''ALTER ROLE [db_datareader] ADD MEMBER ' + @RuntimeQuotedSql + N';'');
    IF ISNULL(IS_ROLEMEMBER(N''db_datawriter'', @pRuntimeLogin), 0) <> 1
        EXEC(N''ALTER ROLE [db_datawriter] ADD MEMBER ' + @RuntimeQuotedSql + N';'');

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
        EXEC(N''GRANT EXECUTE TO ' + @RuntimeQuotedSql + N';'');
    END;
    ';

    EXEC sys.sp_executesql
        @Sql,
        N'@pMigratorLogin SYSNAME, @pRuntimeLogin SYSNAME',
        @pMigratorLogin = @MigratorLogin,
        @pRuntimeLogin  = @RuntimeLogin;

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
