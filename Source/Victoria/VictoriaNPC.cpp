#include "VictoriaNPC.h"

#include "AIController.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/DecalComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"
#include "VictoriaHealthComponent.h"
#include "VictoriaMovementSettings.h"
#include "VictoriaNPCSettings.h"

using ES = EEncounterState;

void UVictoriaNPCMesh::OnChildAttached(USceneComponent* Child)
{
	Super::OnChildAttached(Child);
	UDecalComponent* Decal = Cast<UDecalComponent>(Child);
	if (!Decal || !GetWorld()->IsGameWorld() || !Decal->GetDecalMaterial() ||
		Decal->GetDecalMaterial()->GetFName() != TEXT("M_Blood_Decal")) return;

	APawn* Player = UGameplayStatics::GetPlayerPawn(this,0);
	if (!Player) return;
	TArray<AActor*> Equipment;
	Player->GetAttachedActors(Equipment);
	for (AActor* Item : Equipment)
	{
		if (!Item->IsHidden() && Item->GetClass()->GetName().StartsWith(TEXT("BP_Weapon_")))
		{
			// SpawnDecalAttached sets the final hit transform after OnChildAttached.
			GetWorld()->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateUObject(
				this,&ThisClass::ResolveKitImpact,TWeakObjectPtr<UDecalComponent>(Decal),
				TWeakObjectPtr<AActor>(Item),GFrameCounter));
			break;
		}
	}
}

void UVictoriaNPCMesh::ResolveKitImpact(TWeakObjectPtr<UDecalComponent> Impact, TWeakObjectPtr<AActor> Weapon, uint64 Frame)
{
	AVictoriaNPC* NPC = Cast<AVictoriaNPC>(GetOwner());
	if (!NPC || !Impact.IsValid() || !Weapon.IsValid() || NPC->Health->IsDead() || NPC->LastKitDamageFrame == Frame) return;
	const FVector Point = Impact->GetComponentLocation();
	const FVector Direction = (Point-Weapon->GetActorLocation()).GetSafeNormal();
	FHitResult Hit(NPC,this,Point,-Direction);
	Hit.BoneName = Impact->GetAttachSocketName();
	UGameplayStatics::ApplyPointDamage(NPC,1.f,Direction,Hit,UGameplayStatics::GetPlayerController(this,0),Weapon.Get(),nullptr);
	NPC->LastKitDamageFrame = Frame;
}

AVictoriaNPC::AVictoriaNPC(const FObjectInitializer& Initializer)
	: Super(Initializer.SetDefaultSubobjectClass<UVictoriaNPCMesh>(ACharacter::MeshComponentName))
{
	PrimaryActorTick.bCanEverTick = true;
	Health = CreateDefaultSubobject<UVictoriaHealthComponent>(TEXT("AC_Health"));
	AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;
	AIControllerClass = AAIController::StaticClass();
	bUseControllerRotationYaw = false;
	GetCharacterMovement()->bOrientRotationToMovement = true;
	GetCharacterMovement()->RotationRate = FRotator(0,480,0);
	GetCapsuleComponent()->InitCapsuleSize(32,90);
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Camera,ECR_Ignore);
	GetMesh()->SetRelativeLocationAndRotation(FVector(0,0,-90),FRotator(0,-90,0));
	GetMesh()->SetCollisionProfileName(TEXT("CharacterMesh"));
	GetMesh()->SetCollisionResponseToChannel(ECC_Camera,ECR_Block);
	GetMesh()->SetCollisionResponseToChannel(ECC_Visibility,ECR_Block);
}

void AVictoriaNPC::BeginPlay()
{
	Super::BeginPlay();
	if (!ensure(Settings && Settings->Movement))
	{
		SetActorTickEnabled(false);
		return;
	}
	Mood = bSuspect ? Settings->SuspectBaseline : Settings->ResidentBaseline;
	Health->OnDamaged.AddDynamic(this,&ThisClass::Injured);
	Transition(ES::Watching);
}

bool AVictoriaNPC::Secured() const { return State == ES::Cuffed || State == ES::Captured; }
bool AVictoriaNPC::Hostile() const { return State == ES::Warning || State == ES::Attacking; }
bool AVictoriaNPC::CanCuff() const { return bSuspect && State == ES::Kneeling && StateTime >= Settings->KneelSeconds; }

bool AVictoriaNPC::CanSee(const AActor* Subject) const
{
	if (!Subject) return false;
	FCollisionQueryParams Query(SCENE_QUERY_STAT(NPCSights),false,this);
	Query.AddIgnoredActor(Subject);
	return !GetWorld()->LineTraceTestByChannel(GetActorLocation()+FVector(0,0,50),
		Subject->GetActorLocation()+FVector(0,0,32),ECC_Visibility,Query);
}

void AVictoriaNPC::Speak(FName Line, bool bPlayer) const
{
	if (USoundBase* Sound = Settings->Voices.FindRef(Line))
	{
		if (bPlayer) UGameplayStatics::PlaySound2D(this,Sound);
		else UGameplayStatics::PlaySoundAtLocation(this,Sound,GetActorLocation());
	}
}

void AVictoriaNPC::Transition(ES Next)
{
	if (Controller) Controller->StopMovement();
	State = Next;
	StateTime = NextMove = NextStrike = 0;
	GetMesh()->SetRenderCustomDepth(Next != ES::Dead && Next != ES::Safe);
	GetMesh()->SetCustomDepthStencilValue(Hostile() ? 4 : 3);
	GetCharacterMovement()->MaxWalkSpeed = Next == ES::Fleeing || Next == ES::Attacking ?
		Settings->Movement->RunSpeed : Settings->Movement->WalkSpeed;
	if (Secured() || Next == ES::Clearing)
	{
		GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Pawn,ECR_Ignore);
	}
	if (Next == ES::Safe)
	{
		SetActorHiddenInGame(true);
		SetActorEnableCollision(false);
		SetActorTickEnabled(false);
	}
	if (Next == ES::Warning) Speak("Threat");
	if (Next == ES::Fleeing) Speak("Flee");
	if (Next == ES::Cowering) Speak("Panic");
	Animate();
}

void AVictoriaNPC::Animate()
{
	if (State == ES::Dead || State == ES::Safe) return;
	const bool Moving = GetVelocity().Size2D() > 5;
	FName Clip = Moving ? "Walk" : "Idle";
	switch (State)
	{
	case ES::HandsUp: Clip = StateTime < Settings->CommandDelay ? "Raise" : "HandsUp"; break;
	case ES::Kneeling: Clip = StateTime < Settings->KneelSeconds ? "Lower" : "Kneel"; break;
	case ES::Cuffed:
		Clip = StateTime < Settings->KneelSeconds ? "Rise" : Moving ? "Escort" : "Cuffed";
		break;
	case ES::Captured: Clip = "Cuffed"; break;
	case ES::Cowering: Clip = "Cower"; break;
	case ES::Warning: case ES::Defiant: Clip = "Guard"; break;
	case ES::Attacking: Clip = Moving ? "Run" : "Strike"; break;
	case ES::Fleeing: Clip = Moving ? "Run" : "Cower"; break;
	default: break;
	}
	if (Playing != Clip)
	{
		if (UAnimSequence* Anim = Settings->Animations.FindRef(Clip))
		{
			GetMesh()->PlayAnimation(Anim,true);
			Playing = Clip;
		}
	}
}

void AVictoriaNPC::Stimulus(FVector Delta)
{
	if (Secured() || State == ES::Dead || State == ES::Safe) return;
	Mood = (Mood+Delta).BoundToBox(FVector::ZeroVector,FVector(100));
	QuietTime = 0;
}

void AVictoriaNPC::React()
{
	if (Secured() || Hostile() || State == ES::Safe || State == ES::Dead) return;
	if (Mood.Z >= Settings->High)
	{
		Transition(bSuspect ? ES::Warning : ES::Defiant);
	}
	else if ((Mood.Y >= Settings->High || (bSuspect && Mood.Y > FMath::Max(
		Mood.X * Settings->SuspectWeights.X,Mood.Z * Settings->SuspectWeights.Z))) &&
		State != ES::Fleeing && State != ES::Cowering)
	{
		Transition(bSuspect && Mood.Y < Settings->Shutdown ? ES::Fleeing : ES::Cowering);
	}
}

void AVictoriaNPC::Injured(float, AActor* Causer, AController*, FVector)
{
	if (Causer && Causer->GetClass()->GetName().StartsWith(TEXT("BP_Weapon_"))) LastKitDamageFrame = GFrameCounter;
	for (TActorIterator<AVictoriaNPC> It(GetWorld()); It; ++It)
	{
		if (*It == this || It->CanSee(this))
		{
			It->Stimulus(It->Settings->Injury);
			It->React();
		}
	}
	if (Health->GetHealth() <= 0)
	{
		Transition(ES::Dead);
		SetActorTickEnabled(false);
	}
}

void AVictoriaNPC::Observe(bool bAimedAt, bool bShot, bool bNear)
{
	if (Secured() || State == ES::Dead || State == ES::Safe) return;
	if (bAiming != bAimedAt)
	{
		bAiming = bAimedAt;
		Stimulus(bAiming ? Settings->Aim : Settings->Lower);
	}
	if (bNear && !bCrowding && State != ES::Kneeling) Stimulus(Settings->Crowded);
	bCrowding = bNear;
	if (bShot)
	{
		PeaceTime = 0;
		Stimulus(Settings->Shot);
		React();
	}
}

FName AVictoriaNPC::ContextOrder() const
{
	if (Secured()) return bWaiting ? "Come" : "Stay";
	if (State == ES::Cowering || State == ES::Defiant) return "Calm";
	if (!bSuspect) return "Clear";
	return State == ES::HandsUp ? "Down" : "Hands";
}

void AVictoriaNPC::Command(FName Order, bool bNear)
{
	if (State == ES::Dead || State == ES::Safe || State == ES::Captured || State == ES::Kneeling) return;
	if (Secured())
	{
		if (Order == "Come" || Order == "Stay")
		{
			Speak(Order,true);
			bWaiting = Order == "Stay";
			if (bWaiting && Controller) Controller->StopMovement();
		}
		return;
	}
	const bool Shout = Order == "Hands" || Order == "Down";
	Speak(Order,true);
	if (Hostile() || State == ES::Fleeing) return;
	if (Order != LastOrder) Refusals = 0;
	LastOrder = Order;
	if (Order == "Calm")
	{
		Stimulus(Settings->Spoken - FVector(0,Settings->CalmRelief,0));
		if (Mood.Y < Settings->High && Mood.Z < Settings->High) Transition(ES::Watching);
		return;
	}
	const float Score = Settings->Score(Mood,bSuspect,Order,bNear,Refusals);
	const bool TrustedExit = Order == "Clear" && Mood.X >= Settings->High;
	Stimulus(Shout ? Settings->Shouted : Settings->Spoken);
	if (!TrustedExit && (Score < (bSuspect ? Settings->SuspectResolve : Settings->ResidentResolve) || Mood.Y >= Settings->Shutdown))
	{
		++Refusals;
		Transition(ES::Defiant);
		React();
		if (State == ES::Defiant) Speak(bSuspect ? "Refuse" : "Resist");
		return;
	}
	Refusals = 0;
	Stimulus(Settings->Honored);
	if (Order == "Hands") { Transition(ES::HandsUp); Speak("Yield"); }
	else if (Order == "Down") { Transition(ES::Kneeling); Speak(bSuspect ? "Kneel" : "Resident"); }
	else if (Order == "Clear") { Transition(ES::Clearing); Speak("Safe"); }
	else if (Order == "Come") { Transition(ES::Approaching); Speak("Follow"); }
	else if (Order == "Stay") { Transition(ES::Holding); Speak(bSuspect ? "Wait" : "Resident"); }
}

void AVictoriaNPC::Navigate(FVector Goal, float StopAt)
{
	if (NextMove > 0) return;
	NextMove = Settings->RepathSeconds;
	if (AAIController* AI = Cast<AAIController>(Controller))
	{
		AI->MoveToLocation(Goal,StopAt,false,true,true,false,nullptr,false);
	}
}

void AVictoriaNPC::Tick(float Dt)
{
	Super::Tick(Dt);
	APawn* Player = UGameplayStatics::GetPlayerPawn(this,0);
	if (!Player || State == ES::Dead || State == ES::Captured || State == ES::Safe) return;
	StateTime += Dt;
	NextMove -= Dt;
	const FVector Goal = Player->GetActorLocation();
	const FVector Delta = Goal-GetActorLocation();
	const float Range = Delta.Size2D();
	if (!Secured())
	{
		QuietTime += Dt;
		PeaceTime += Dt;
		if (QuietTime > Settings->RecoveryDelay && !bAiming)
		{
			const FVector Base = bSuspect ? Settings->SuspectBaseline : Settings->ResidentBaseline;
			const FVector Rate = Settings->RecoveryPerSecond;
			Mood.X = FMath::FInterpConstantTo(Mood.X,Base.X,Dt,Rate.X);
			Mood.Y = FMath::FInterpConstantTo(Mood.Y,Base.Y,Dt,Rate.Y);
			Mood.Z = FMath::FInterpConstantTo(Mood.Z,Base.Z,Dt,Rate.Z);
		}
		if (PeaceTime >= 10 && !bAiming && !Hostile())
		{
			Stimulus(Settings->Peaceful);
			PeaceTime = 0;
		}
	}
	// The kit outlines every custom-depth writer, including actors behind walls.
	const bool bVisible = CanSee(Player);
	GetMesh()->SetRenderCustomDepth(bVisible);
	if (GetVelocity().Size2D() < 5 && !Secured() && bVisible)
	{
		SetActorRotation(FMath::RInterpTo(GetActorRotation(),Delta.GetSafeNormal2D().Rotation(),Dt,6));
	}
	switch (State)
	{
	case ES::Clearing:
		if (FVector::Dist2D(GetActorLocation(),Settings->SafePoint) < 44) Transition(ES::Safe);
		else Navigate(Settings->SafePoint,18);
		break;
	case ES::Cuffed:
		if (!bWaiting && StateTime >= Settings->KneelSeconds) Navigate(Goal,Settings->FollowDistance);
		break;
	case ES::Approaching:
		if (Range <= Settings->FollowDistance+15) Transition(ES::Holding);
		else Navigate(Goal,Settings->FollowDistance);
		break;
	case ES::Fleeing:
		if (StateTime > Settings->FleeSeconds) Transition(ES::Cowering);
		else Navigate(Settings->Retreat,25);
		break;
	case ES::Warning:
		if (StateTime >= Settings->AttackWarning) Transition(ES::Attacking);
		break;
	case ES::Attacking:
		if (Mood.Z < Settings->High && QuietTime > Settings->RecoveryDelay) Transition(ES::Defiant);
		else if (Range > Settings->StrikeRange || !bVisible) Navigate(Goal,Settings->StrikeRange*.65f);
		else if (StateTime >= NextStrike)
		{
			NextStrike = StateTime + Settings->StrikeInterval;
			UGameplayStatics::ApplyDamage(Player,Settings->StrikeDamage,Controller,this,nullptr);
		}
		break;
	default: break;
	}
	Animate();
}

FString AVictoriaNPC::Status() const
{
	switch (State)
	{
	case ES::Warning: return TEXT("THREAT - BACK UP");
	case ES::Attacking: return TEXT("HOSTILE");
	case ES::HandsUp: return TEXT("HANDS UP");
	case ES::Kneeling: return TEXT("SURRENDERED");
	case ES::Cuffed: return bWaiting ? TEXT("CUFFED / WAITING") : TEXT("CUFFED");
	case ES::Clearing: return TEXT("LEAVING");
	case ES::Approaching: return TEXT("APPROACHING");
	case ES::Holding: return TEXT("STANDING BY");
	case ES::Defiant: return TEXT("DEFIANT");
	case ES::Cowering: return TEXT("PANICKED");
	case ES::Fleeing: return TEXT("FLEEING");
	case ES::Captured: return TEXT("IN CUSTODY");
	default: return TEXT("WATCHING");
	}
}
