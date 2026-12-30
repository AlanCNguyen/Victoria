#pragma once

#include "CoreMinimal.h"
#include "DynamicMesh/DynamicMesh3.h"

struct FVictoriaWallFragment
{
	UE::Geometry::FDynamicMesh3 Mesh;
	FBox Bounds = FBox(ForceInit);
};

struct FVictoriaWallGridQuad
{
	FIntVector Corners[4];
	int32 Axis = 0, Sign = 1;
};

struct FVictoriaWallTileMesh
{
	int32 Tile = 0;
	UE::Geometry::FDynamicMesh3 Mesh;
};

// Connected material inside one tile. Edges hold the island of each boundary cell (left, right, top, bottom).
struct FVictoriaWallTileTopology
{
	struct FIsland
	{
		int32 Cells = 0;
		FIntRect Bounds;
		bool bAnchored = false;
	};
	TArray<FIsland> Islands;
	TArray<uint16> Edges[4];
};

struct FVictoriaWallGrid
{
	FTransform Frame;
	FVector Size = FVector::ZeroVector;
	int32 Thin = 0, U = 1, V = 2, Width = 0, Height = 0, TileSize = 64, TilesX = 0, TilesY = 0;
	TBitArray<> Solid, Dirty;
	bool bCheckConnectivity = false;
	TArray<int32> ReleasedCells;
	TArray<TSharedPtr<const TArray<FVictoriaWallGridQuad>, ESPMode::ThreadSafe>> Tiles;
	TArray<TSharedPtr<const FVictoriaWallTileTopology, ESPMode::ThreadSafe>> Topology;
	int32 Triangles = 0, LabeledTiles = 0;

	bool Initialize(FTransform InFrame, FVector InSize, double CellSize, int32 MaxCells, int32 InTileSize);
	bool Carve(FVector Center, double Radius);
	// Area of material already gone within Range of Center.
	double MissingArea(FVector Center, double Range) const;
	bool Trace(FVector Point, FVector Direction, FVector End, FVector& Exit) const;
	bool Build(const FVictoriaWallGrid* Previous, int32 TriangleLimit, double IslandExtent,
		TArray<FVictoriaWallTileMesh>& Changed, TArray<FVictoriaWallFragment>& Fragments, int32& BuiltTiles);
	int32 RemovedCells() const;
	int64 AllocatedBytes() const;

private:
	bool At(int32 X, int32 Y) const;
	void Clear(int32 X, int32 Y);
	FIntRect TileRect(int32 Tile) const;
	FVictoriaWallTileTopology Label(int32 Tile, TArray<uint16>& Labels) const;
	bool Release(double IslandExtent, TArray<FVictoriaWallFragment>& Fragments);
	TArray<FVictoriaWallGridQuad> Quads(int32 X0, int32 Y0, int32 X1, int32 Y1) const;
	bool MakeMesh(const TArray<TSharedPtr<const TArray<FVictoriaWallGridQuad>, ESPMode::ThreadSafe>>& Parts,
		int32 Limit, UE::Geometry::FDynamicMesh3& Mesh) const;
};
