IF OBJECT_ID('dbo.raw_manifestos', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.raw_manifestos (
        id INT IDENTITY(1,1) PRIMARY KEY,
        manifest_id INT NOT NULL,
        numero_encomenda NVARCHAR(100) NULL,
        sale_order NVARCHAR(100) NULL,
        data_manifesto NVARCHAR(50) NULL,
        servico NVARCHAR(100) NULL,
        volume NVARCHAR(50) NULL,
        pais NVARCHAR(100) NULL,
        embalador NVARCHAR(150) NULL,
        tempo_execucao NVARCHAR(50) NULL,
        created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
    );
END;
GO

IF NOT EXISTS (
    SELECT 1
    FROM sys.indexes
    WHERE name = 'UX_raw_manifestos_manifest_row'
      AND object_id = OBJECT_ID('dbo.raw_manifestos')
)
BEGIN
    CREATE UNIQUE INDEX UX_raw_manifestos_manifest_row
        ON dbo.raw_manifestos (
            manifest_id,
            numero_encomenda,
            sale_order,
            data_manifesto
        );
END;
GO
