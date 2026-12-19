-- SQL Server schema for SqlServerStore.
-- NOT TESTED: no SQL Server instance was available while building this project.

CREATE TABLE dbo.Product (
    Sku             NVARCHAR(20)  NOT NULL PRIMARY KEY,
    Name            NVARCHAR(120) NOT NULL,
    Category        NVARCHAR(50)  NOT NULL,
    Barcode         CHAR(13)      NULL,
    Price           DECIMAL(12,2) NOT NULL,
    TaxRate         DECIMAL(5,4)  NOT NULL,
    ReorderLevel    INT           NOT NULL DEFAULT 0,
    ReorderQuantity INT           NOT NULL DEFAULT 0,
    IsActive        BIT           NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX UX_Product_Barcode ON dbo.Product (Barcode) WHERE Barcode IS NOT NULL;

CREATE TABLE dbo.StockMovement (
    MovementId  BIGINT IDENTITY PRIMARY KEY,
    Sku         NVARCHAR(20)  NOT NULL REFERENCES dbo.Product (Sku),
    Quantity    INT           NOT NULL,
    Type        TINYINT       NOT NULL,   -- MovementType enum
    UnitCost    DECIMAL(14,4) NOT NULL,
    Timestamp   DATETIME2(0)  NOT NULL,
    Reference   NVARCHAR(60)  NOT NULL DEFAULT N''
);
CREATE INDEX IX_StockMovement_Sku ON dbo.StockMovement (Sku, MovementId) INCLUDE (Quantity, Type, UnitCost, Timestamp);

CREATE TABLE dbo.Sale (
    ReceiptNo         NVARCHAR(20)  NOT NULL PRIMARY KEY,
    Timestamp         DATETIME2(0)  NOT NULL,
    Kind              TINYINT       NOT NULL,   -- 0 Sale, 1 Return
    OriginalReceiptNo NVARCHAR(20)  NULL REFERENCES dbo.Sale (ReceiptNo),
    Cashier           NVARCHAR(40)  NOT NULL DEFAULT N'',
    Note              NVARCHAR(200) NOT NULL DEFAULT N'',
    RoundOff          DECIMAL(6,2)  NOT NULL DEFAULT 0
);
CREATE INDEX IX_Sale_Timestamp ON dbo.Sale (Timestamp);

CREATE TABLE dbo.SaleLine (
    ReceiptNo    NVARCHAR(20)  NOT NULL REFERENCES dbo.Sale (ReceiptNo),
    LineNo       INT           NOT NULL,
    Sku          NVARCHAR(20)  NOT NULL,
    Name         NVARCHAR(120) NOT NULL,
    Category     NVARCHAR(50)  NOT NULL,
    Quantity     INT           NOT NULL,
    UnitPrice    DECIMAL(12,2) NOT NULL,
    TaxRate      DECIMAL(5,4)  NOT NULL,
    Discount     DECIMAL(12,2) NOT NULL,
    TaxableValue DECIMAL(12,2) NOT NULL,
    Tax          DECIMAL(12,2) NOT NULL,
    UnitCost     DECIMAL(14,4) NOT NULL,
    CONSTRAINT PK_SaleLine PRIMARY KEY (ReceiptNo, LineNo)
);

CREATE TABLE dbo.SalePayment (
    ReceiptNo NVARCHAR(20)  NOT NULL REFERENCES dbo.Sale (ReceiptNo),
    PaymentNo INT           NOT NULL,
    Method    TINYINT       NOT NULL,   -- 0 Cash, 1 Card, 2 Upi
    Amount    DECIMAL(12,2) NOT NULL,
    CONSTRAINT PK_SalePayment PRIMARY KEY (ReceiptNo, PaymentNo)
);
