#include "VictoriaWallGrid.h"

#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"
#include "DynamicMesh/DynamicMeshAABBTree3.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FVictoriaWallGridTest, "Victoria.WallGrid.BoundedOccupancy",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace
{
	// Accumulates published tiles the way the component does, then ray tests every tile.
	bool BuildTiles(FVictoriaWallGrid& Grid, const FVictoriaWallGrid* Previous, int32 Limit, double Extent,
		TMap<int32, UE::Geometry::FDynamicMesh3>& Panel, TArray<FVictoriaWallFragment>& Pieces, int32& Built,
		int32* Published = nullptr)
	{
		TArray<FVictoriaWallTileMesh> Changed;
		if (!Grid.Build(Previous, Limit, Extent, Changed, Pieces, Built)) return false;
		if (Published) *Published = Changed.Num();
		for (auto& Item : Changed) Panel.Add(Item.Tile, MoveTemp(Item.Mesh));
		return true;
	}

	bool Covered(const TMap<int32, UE::Geometry::FDynamicMesh3>& Panel, FVector Point)
	{
		for (const auto& Pair : Panel)
		{
			UE::Geometry::FDynamicMeshAABBTree3 Tree(&Pair.Value, true);
			if (Tree.FindNearestHitTriangle(FRay3d(Point - FVector(1,0,0), FVector(1,0,0))) >= 0) return true;
		}
		return false;
	}
}

bool FVictoriaWallGridTest::RunTest(const FString& Parameters)
{
	using namespace UE::Geometry;
	FVictoriaWallGrid Grid;
	TestFalse(TEXT("reject oversized layout"), Grid.Initialize(FTransform::Identity, FVector(2,260,260), .25, 1024, 64));
	if (!TestTrue(TEXT("initialize bounded panel"), Grid.Initialize(FTransform::Identity, FVector(2,260,260), .25, 2097152, 64))) return false;
	TArray<FVector> Hits;
	for (int32 I = 0; I < 192; ++I)
	{
		const FVector Hit(-1, -105 + (I%16)*14, -105 + (I/16)*18);
		TestTrue(TEXT("new material cut"), Grid.Carve(Hit, 1.8));
		Hits.Add(Hit);
	}
	TestFalse(TEXT("isolated cuts do not need global connectivity"), Grid.bCheckConnectivity);
	const int32 Cells = Grid.Solid.Num(), Removed = Grid.RemovedCells();
	TestTrue(TEXT("repeat air does not change occupancy"), !Grid.Carve(Hits[0], 1.8));
	TestEqual(TEXT("fixed field size"), Grid.Solid.Num(), Cells);
	TestEqual(TEXT("air leaves removed count unchanged"), Grid.RemovedCells(), Removed);
	TMap<int32, FDynamicMesh3> Mesh;
	TArray<FVictoriaWallFragment> Pieces;
	int32 Built = 0;
	if (!TestTrue(TEXT("build 192 holes"), BuildTiles(Grid, nullptr, 60000, 12, Mesh, Pieces, Built))) return false;
	for (FVector Hit : Hits)
	{
		FVector Exit;
		TestTrue(TEXT("completed grid trace"), Grid.Trace(Hit, FVector(1,0,0), Hit+FVector(20,0,0), Exit));
		TestFalse(TEXT("render triangles agree"), Covered(Mesh, Hit));
	}
	int32 Inverted = 0;
	for (const auto& Pair : Mesh)
		for (int32 T : Pair.Value.TriangleIndicesItr())
		{
			const FVector3d Normal = Pair.Value.GetTriNormal(T), Center = Pair.Value.GetTriCentroid(T);
			Inverted += FMath::Abs(Normal.X) > .5 && Normal.X * Center.X <= 0.;
		}
	TestEqual(TEXT("front and back faces point out of the panel"), Inverted, 0);
	TestTrue(TEXT("intact material is rendered"), Covered(Mesh, FVector(-1,-98,-105)));
	FVector Exit;
	TestFalse(TEXT("unhit bridge remains cover"), Grid.Trace(FVector(-1,-98,-105), FVector(1,0,0), FVector(20,-98,-105), Exit));
	TestTrue(TEXT("grid bounded bytes"), Grid.AllocatedBytes() < 8*1024*1024);
	FVictoriaWallGrid Next = Grid;
	TestTrue(TEXT("new cut after 192"), Next.Carve(FVector(-1,120,120),1.8));
	TMap<int32, FDynamicMesh3> Changed = Mesh;
	Built = 0;
	int32 Published = 0;
	TestTrue(TEXT("incremental tile update"), BuildTiles(Next,&Grid,60000,12,Changed,Pieces,Built,&Published));
	TestTrue(TEXT("local tiles only"), Built > 0 && Built < 5 && Published == Built);
	TestFalse(TEXT("published tile shows the new hole"), Covered(Changed, FVector(-1,120,120)));
	int32 Reused = 0;
	for (int32 I = 0; I < Grid.Tiles.Num(); ++I) Reused += Grid.Tiles[I].Get() == Next.Tiles[I].Get();
	TestTrue(TEXT("unaffected tiles shared"), Reused > 0);
	TestTrue(TEXT("old hole survives new snapshot"), Next.Trace(Hits[0],FVector(1,0,0),Hits[0]+FVector(20,0,0),Exit));
	FVictoriaWallGrid Rejected = Next;
	Rejected.Carve(FVector(-1,115,-120),1.8);
	TArray<FVictoriaWallTileMesh> Failed;
	Built = 0;
	TestFalse(TEXT("triangle budget rejection"), Rejected.Build(&Next,12,12,Failed,Pieces,Built));
	TestEqual(TEXT("rejected build publishes nothing"), Failed.Num(), 0);
	TestFalse(TEXT("rejected copy did not mutate committed cover"), Next.Trace(FVector(-1,115,-120),FVector(1,0,0),FVector(20,115,-120),Exit));
	TestTrue(TEXT("committed old hole preserved"), Next.Trace(Hits[0],FVector(1,0,0),Hits[0]+FVector(20,0,0),Exit));

	FVictoriaWallGrid Ring;
	Ring.Initialize(FTransform::Identity,FVector(2,40,40),.25,2097152,16);
	for (int32 I = 0; I < 24; ++I)
	{
		const double A = I*UE_TWO_PI/32.;
		Ring.Carve(FVector(-1,4*FMath::Cos(A),4*FMath::Sin(A)),1.);
	}
	TestTrue(TEXT("overlapping cuts require global connectivity"), Ring.bCheckConnectivity);
	TMap<int32, FDynamicMesh3> Partial;
	Pieces.Reset(); Built = 0;
	TestTrue(TEXT("partial ring build"), BuildTiles(Ring,nullptr,60000,12,Partial,Pieces,Built));
	TestEqual(TEXT("connected centre retained"), Pieces.Num(),0);
	TestFalse(TEXT("connected centre blocks"), Ring.Trace(FVector(-1,0,0),FVector(1,0,0),FVector(20,0,0),Exit));
	FVictoriaWallGrid Closed = Ring;
	for (int32 I = 24; I < 32; ++I)
	{
		const double A = I*UE_TWO_PI/32.;
		Closed.Carve(FVector(-1,4*FMath::Cos(A),4*FMath::Sin(A)),1.);
	}
	TMap<int32, FDynamicMesh3> Released = Partial;
	Built = 0;
	TestTrue(TEXT("complete ring build"), BuildTiles(Closed,&Ring,60000,12,Released,Pieces,Built));
	TestTrue(TEXT("cross-tile disconnected piece released"), Pieces.Num() > 0);
	TestTrue(TEXT("cached connectivity relabels only the changed tiles"), Closed.LabeledTiles > 0 && Closed.LabeledTiles < 10);
	TestFalse(TEXT("released centre is not rendered"), Covered(Released, FVector(-1,0,0)));
	TestTrue(TEXT("released centre is air"), Closed.Trace(FVector(-1,0,0),FVector(1,0,0),FVector(20,0,0),Exit));
	FVictoriaWallGrid Later = Closed;
	Later.Carve(FVector(-1,15,15),1.);
	TMap<int32, FDynamicMesh3> LaterMesh = Released;
	Pieces.Reset(); Built = 0;
	TestTrue(TEXT("later update"), BuildTiles(Later,&Closed,60000,12,LaterMesh,Pieces,Built));
	TestEqual(TEXT("no repeated island"), Pieces.Num(),0);
	TestTrue(TEXT("old released gap remains air"), Later.Trace(FVector(-1,0,0),FVector(1,0,0),FVector(20,0,0),Exit));
	const int32 LocalBuilt = Built;
	FVictoriaWallGrid Empty;
	Empty.Initialize(FTransform::Identity,FVector(2,40,40),.25,2097152,16);
	Empty.Solid.Init(false,Empty.Solid.Num());
	TMap<int32, FDynamicMesh3> EmptyMesh;
	Pieces.Reset(); Built = 0;
	TestTrue(TEXT("fully removed facing builds"), BuildTiles(Empty,nullptr,60000,12,EmptyMesh,Pieces,Built));
	TestEqual(TEXT("fully removed facing has no triangles"),Empty.Triangles,0);
	TestTrue(TEXT("fully removed facing is air"),Empty.Trace(FVector(-1,0,0),FVector(1,0,0),FVector(20,0,0),Exit));
	Empty.Solid[(Empty.Height/2-1)*Empty.Width + Empty.Width/2-1] = true;
	TestFalse(TEXT("corner grazing retains diagonal solid cell"),Empty.Trace(FVector(-1,0,0),FVector(1,0,0),FVector(20,0,0),Exit));
	TestFalse(TEXT("reverse corner grazing retains diagonal solid cell"),Empty.Trace(FVector(1,0,0),FVector(-1,0,0),FVector(-20,0,0),Exit));
	TestFalse(TEXT("empty tiles are safe to query"), Covered(EmptyMesh, FVector(-1,0,0)));
	AddInfo(FString::Printf(TEXT("GRID 192 holes: %d cells, %lld cache bytes, %d triangles; later update rebuilt %d tiles"),
		Cells,Grid.AllocatedBytes(),Grid.Triangles,LocalBuilt));
	return true;
}
#endif
